# Pebble.exe key-code table: what 0xa3, 0x24, 0x23, 0xa1, 0x72, 0x50 mean

**Binary:** `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` (image base `0x140000000`).
**Script executed:** `C:\Users\User\AppData\Local\Temp\opencode\user-launch\keytable.py`
**Raw output file:** `C:\Users\User\AppData\Local\Temp\opencode\user-launch\keytable_out.txt` (UTF-8, 199 lines, 0 bytes > 0x7f)

## Answer (short)

The key codes are **indices into a 194-entry key-name table at VA `0x14272a990`**, whose names are the
winit `KeyCode` variant names in winit's declaration order (`Backquote`=0, ..., `F35`=193):

| code | action (keybind table) | key name | physical key |
|------|-------------------------|----------|---------------|
| `0xa3` (163) | Camera View | `F5` | **F5** |
| `0x24` (36)  | Isometric View | `KeyR` | **R** |
| `0x23` (35)  | Drop Item | `KeyQ` | **Q** |
| `0xa1` (161) | Debug Info | `F3` | **F3** |
| `0x72` (114) | Pause | `Escape` | **Escape** |
| `0x50` (80)  | Rotate View Left | `ArrowLeft` | **Left Arrow** |

They are NOT Windows virtual-key codes and NOT ASCII: each byte is the discriminant of the game's key
enum, which mirrors the `winit::keyboard::KeyCode` variant order (so `KeyQ`=35, `KeyR`=36, `F3`=161,
`F5`=163, `Escape`=114, `ArrowLeft`=80, `KeyW`=41, `Space`=62, `ShiftLeft`=60, `F11`=169, etc.).
The 42-entry keybind table confirms this: Move Forward=`0x29` (`KeyW`), Move Left=`0x13` (`KeyA`),
Move Back=`0x25` (`KeyS`), Move Right=`0x16` (`KeyD`), Jump/Fly Up=`0x3e` (`Space`),
Sneak/Fly Down=`0x3c` (`ShiftLeft`), Hotbar Slot 1..9=`0x06..0x0e` (`Digit1..Digit9`),
Fullscreen=`0xa9` (`F11`, matching README.txt "F11 (or Settings > Fullscreen) switches between a
window and fullscreen").

## Evidence / exact references

### 1. Keybind table (action -> device byte, key code byte)
- Static table base VA `0x1426ef00` region; first entry at `0x1426ef148`; 42 entries, stride `0x28` (40 bytes).
  Each entry: `&str` label at `+0x00` (ptr, len), `+0x10` device byte, `+0x11` key-code byte,
  `+0x18`/`+0x20` extra fields.
- Code references (disassembly of `.text` at `0x14019a25c`):
  ```
  0x14019a25c: lea      rax, [rip + 0x2554ee5]        ; 0x1426ef148 (keybind table base)
  0x14019a263: mov      rcx, qword ptr [rdx + rax]
  0x14019a26f: mov      r15, qword ptr [rdx + rax + 8]
  0x14019a274: movzx    ecx, byte ptr [rdx + rax + 0x10]
  0x14019a279: mov      byte ptr [rsp + 0x6f], cl
  0x14019a27d: movzx    ebp, byte ptr [rdx + rax + 0x11]
  ```
- Bounds check / lookup at `0x14019b0f3`:
  ```
  0x14019b0f3: cmp      rcx, 0x29
  0x14019b0f7: ja       0x14019c24a
  0x14019b104: lea      rcx, [rcx + rcx*4]
  0x14019b108: lea      r8, [rip + 0x2554039]       ; 0x1426ef148
  0x14019b10f: mov      rdx, qword ptr [r8 + rcx*8]
  0x14019b113: mov      r8, qword ptr [r8 + rcx*8 + 8]
  ```
- Table entries read directly (see STEP 3b output): e.g. at `0x1426ef3c0+0x28*0`? Exact addresses:
  - Pause entry: label ptr `0x1426eefdf` ("Pause", len 5), code byte at `0x1426ef350+0x11` = `0x72`.
  - Camera View entry: label ptr `0x1426ef00c` ("Camera View", len 11), code byte at `0x1426ef448` = `0xa3`.
  - Isometric View entry: label ptr `0x1426ef017` ("Isometric View", len 14), code byte at `0x1426ef470` = `0x24`.
  - Drop Item entry: label ptr `0x1426eefd6` ("Drop Item", len 9), code byte at `0x1426ef2e8` = `0x23`.
  - Debug Info entry: label ptr `0x1426ef13c` ("Debug Info", len 10), code byte at `0x1426ef788+0x11` = `0xa1`.
  - Rotate View Left entry: label ptr `0x1426ef025` ("Rotate View Left", len 16), code byte at `0x1426ef490+0x11` = `0x50`.

### 2. Key-name table (code -> name)
- Table VA `0x14272a990` .. `0x14272b5b0`: 194 entries of 16 bytes `(&str ptr, len)`.
  Example entries at `0x14272a990 + idx*0x10`:
  - `0x72` -> `0x14272b0b0`: ptr `0x14272a7b6`, len 6 -> `Escape`
  - `0xa1` -> `0x14272b3a0`: ptr `0x14272a934`, len 2 -> `F3`
  - `0xa3` -> `0x14272b3c0`: ptr `0x14272a938`, len 2 -> `F5`
  - `0x23` -> `0x14272abc0`: ptr `0x14272a521`, len 4 -> `KeyQ`
  - `0x24` -> `0x14272abd0`: ptr `0x14272a525`, len 4 -> `KeyR`
  - `0x50` -> `0x14272ae90`: ptr `0x14272a63c`, len 9 -> `ArrowLeft`
- The names themselves are concatenated in `.rdata` at `0x14272a458` .. `0x14272a994`
  (`BackquoteBackslash...F35`, first byte `0x14272a458`, last name `F35` at `0x14272a98d`).
  There is NO NUL-separated run of key names (the task's STEP 2 assumption); Rust `&str`
  literals carry no terminator, so the names appear as one 1336-char ASCII run referenced by the
  `(ptr,len)` array.
- Code-level confirmation: the match function at `0x1408517e0` dispatches through a 256-entry
  jump table at `0x14271a8d0` (`lea r8, [rip + 0x1ec90db]`; `movsxd rcx, dword ptr [r8 + rcx*4]`;
  `add rcx, r8`; `jmp rcx`). For code `0x72` the handler is `0x1408519a8`:
  ```
  0x1408519a8: lea      r8, [rip + 0x1ed8e07]   ; 0x14272a7b6 = "Escape"
  0x1408519af: jmp      0x140852052
  0x140852052: mov      r9d, 6                   ; length of "Escape"
  0x140852058: mov      rcx, rax
  0x14085205b: call     0x1414fe4c0
  ```
  Likewise code `0xa1` -> handler `0x140851e4b` -> `0x14272a934` "F3" (len 2) and code `0xa3` ->
  handler `0x140851e3f` -> `0x14272a938` "F5" (len 2); code `0x23` -> `0x14272a521` "KeyQ" (len 4),
  `0x24` -> `0x14272a525` "KeyR" (len 4), `0x50` -> `0x14272a63c` "ArrowLeft" (len 9).
  The full 0..193 name list is exactly the winit `KeyCode` enum order
  (`Backquote, Backslash, BracketLeft, BracketRight, Comma, Digit0..Digit9, Equal, IntlBackslash,
  IntlRo, IntlYen, KeyA..KeyZ, Minus, Period, Quote, Semicolon, Slash, AltLeft, AltRight,
  Backspace, CapsLock, ContextMenu, ControlLeft, ControlRight, Enter, SuperLeft, SuperRight,
  ShiftLeft, ShiftRight, Space, Tab, Convert, KanaMode, Lang1..Lang5, NonConvert, Delete, End,
  Help, Home, Insert, PageDown, PageUp, ArrowDown, ArrowLeft, ArrowRight, ArrowUp, NumLock,
  Numpad0..Numpad9, NumpadAdd, ... Escape, Fn, FnLock, PrintScreen, ScrollLock, Pause, BrowserBack,
  ... F1..F35`).

### 3. Import table (WIN32 input APIs present)
From STEP 6: USER32.dll imports `GetAsyncKeyState` (IAT `0x14341cbf8`), `GetKeyState`
(`0x14341cc10`), `GetKeyboardState` (`0x14341cc20`), `GetRawInputData` (`0x14341cc30`),
`MapVirtualKeyExW` (`0x14341cc90`), `MapVirtualKeyW` (`0x14341cc98`),
`MsgWaitForMultipleObjectsEx` (`0x14341ccb0`), `RegisterRawInputDevices` (`0x14341ccc0`),
`ToUnicode` (`0x14341cd38`), `ToUnicodeEx` (`0x14341cd40`), and `PeekMessageW` (`0x14341d348`).
imm32.dll has none of the searched names. These are the winit/windows message-pump imports; the
game's own key codes are not VKs (no VK value equals these codes for the bound keys: e.g. F5 VK is
`0x74`, Escape VK is `0x1b`, Q VK is `0x51`, R VK is `0x52`, F3 VK is `0x72`).

### 4. UTF-16LE check
STEP 5 found no UTF-16LE strings containing `Control` or `Shift` in `.rdata`.

## Script output (verbatim)

```text
ImageBase = 0x140000000
SECTION .text    VA=0x140001000 VSize=0x2625950 RawOff=0x400 RawSize=0x2625a00
SECTION .data    VA=0x142627000 VSize=0x98940 RawOff=0x2625e00 RawSize=0x98a00
SECTION .rdata   VA=0x1426c0000 VSize=0xacc810 RawOff=0x26be800 RawSize=0xacca00
SECTION .pdata   VA=0x14318d000 VSize=0x9f390 RawOff=0x318b200 RawSize=0x9f400
SECTION .xdata   VA=0x14322d000 VSize=0x1eceb8 RawOff=0x322a600 RawSize=0x1ed000
SECTION .bss     VA=0x14341a000 VSize=0x5e0 RawOff=0x0 RawSize=0x0
SECTION .idata   VA=0x14341b000 VSize=0x52fc RawOff=0x3417600 RawSize=0x5400
SECTION .tls     VA=0x143421000 VSize=0x10 RawOff=0x341ca00 RawSize=0x200
SECTION .rsrc    VA=0x143422000 VSize=0xe580 RawOff=0x341cc00 RawSize=0xe600
SECTION .reloc   VA=0x143431000 VSize=0x19af0 RawOff=0x342b200 RawSize=0x19c00

== STEP 1: ASCII/UTF-8 needles (max 3 hits each, 40 bytes context) ==
[Left Control] (no hits)
[LControl] (no hits)
[LCtrl] (no hits)
[Left Ctrl] VA=0x14279b7ea sec=.rdata off=0xdb7ea ctx=b'",\n    "Left Click": "Left Click",\n    "Left Ctrl": "Left Ctrl",\n    "Left Shift": "Left '
[Left Ctrl] VA=0x14279b7f7 sec=.rdata off=0xdb7f7 ctx=b'Click": "Left Click",\n    "Left Ctrl": "Left Ctrl",\n    "Left Shift": "Left Shift",\n    "'
[Left Ctrl] VA=0x142860c98 sec=.rdata off=0x1a0c98 ctx=b'   "Left Click": "Clic izquierdo",\n    "Left Ctrl": "Ctrl Izquierda",\n    "Left Shift": "'
[Control] VA=0x14085b984 sec=.text off=0x85a984 ctx=b'\xe9\xfd\x18\x00\x00H\xb9BracketRH3\nD\x8bJ\x08I\x81\xf1ightI\t\xc9\x0f\x84\xf9\x12\x00\x00H\xb9ControlRH3\nD\x8bJ\x08I\x81\xf1ightI\t\xc9\x0f\x84q\x13\x00\x00H\xb9NumpadDiH3\nD\x8bJ'
[Control] VA=0x14085c8e7 sec=.text off=0x85b8e7 ctx=b'\x00\x00I\xb9ContextML3\nI\xbatextMenuL3R\x03M\t\xca\x0f\x84\x9b\x04\x00\x00I\xb9ControlLL3\nH3J\x03L\t\xc9\x0f\x84\xf6\x04\x00\x00H\xb9NumpadClH3\nI\xb9padClear'
[Control] VA=0x1426e8c79 sec=.rdata off=0x28c79 ctx=b'e Chat & Multiplayer SettingsKeybinds & Controller SettingsSave and Quit to TitleSettin'
[Left Shift] VA=0x14279b808 sec=.rdata off=0xdb808 ctx=b'ck",\n    "Left Ctrl": "Left Ctrl",\n    "Left Shift": "Left Shift",\n    "Left and right but'
[Left Shift] VA=0x14279b816 sec=.rdata off=0xdb816 ctx=b' Ctrl": "Left Ctrl",\n    "Left Shift": "Left Shift",\n    "Left and right buttons each have'
[Left Shift] VA=0x142860cbb sec=.rdata off=0x1a0cbb ctx=b'    "Left Ctrl": "Ctrl Izquierda",\n    "Left Shift": "Shift izq.",\n    "Left and right but'
[LShift] (no hits)
[Key Ctrl] (no hits)
[Ctrl] VA=0x14279b7ef sec=.rdata off=0xdb7ef ctx=b'  "Left Click": "Left Click",\n    "Left Ctrl": "Left Ctrl",\n    "Left Shift": "Left '
[Ctrl] VA=0x14279b7fc sec=.rdata off=0xdb7fc ctx=b'": "Left Click",\n    "Left Ctrl": "Left Ctrl",\n    "Left Shift": "Left Shift",\n    "'
[Ctrl] VA=0x1427b8170 sec=.rdata off=0xf8170 ctx=b'Right Click": "Right Click",\n    "Right Ctrl": "Right Ctrl",\n    "Right Shift": "Rig'
[keybind] VA=0x140c4971f sec=.text off=0xc4871f ctx=b'\t\xca\x0f\x85\x96\x03\x00\x00\xb1)\x88H\x01\xc6\x00\x00\xc3\x81:font\x0f\x85\x81\x03\x00\x00\xb1\x13\x88H\x01\xc6\x00\x00\xc3H\xb9keybindsH9\n\x0f\x84\x89\x03\x00\x00H\xb9graphicsH9\n\x0f\x84\xc7\x03\x00\x00H\xb9lightingH'
[keybind] VA=0x14172d5dd sec=.text off=0x172c5dd ctx=b'\x00\x00\x06\x00\x00\x00\xe9\x19\x0b\x00\x00H\x8b\x84$\x88\x00\x00\x00H\xb9settingsH9\x08\x0f\x84+\t\x00\x00H\xb9keybindsH9\x08\x0f\x85\xe0\n\x00\x00\xc7\x84$\x00\x02\x00\x00\t\x00\x00\x00\xe9\xdb\n\x00\x00H\x8b\x8c$\x88\x00\x00\x00H\x8b\x01H\xbas'
[keybind] VA=0x1426eef54 sec=.rdata off=0x2ef54 ctx=b'\x00\x00\x00\x00\x98\x01\x00\x00\x1d\x00\x00\x00\x8c)nB\x01\x00\x00\x00\x0f\x00\x00\x00\x00\x00\x00\x00\xd1\x0f\x00\x001\x00\x00\x00src/keybinds.rs\x00Move ForwardMove LeftMove BackMove '
[Keybind] VA=0x1426c17f0 sec=.rdata off=0x17f0 ctx=b'to TitleSave and Quit totroller SettingsKeybinds & ContrAudio & GraphicsI8\x99\xfd\xf69\x99\xfd\xf69\x99\xfd\xf69\x99'
[Keybind] VA=0x1426e8c6e sec=.rdata off=0x28c6e ctx=b'raphicsVoice Chat & Multiplayer SettingsKeybinds & Controller SettingsSave and Quit to '
[Keybind] VA=0x142799c36 sec=.rdata off=0xd9c36 ctx=b'"Kettle Return",\n    "Key": "Key",\n    "Keybinds": "Keybinds",\n    "Keystone Hold": "Ke'
[Pause] VA=0x14085bca3 sec=.text off=0x85aca3 ctx=b'\xb9rRefreshL3J\x06I\t\xc9\x0f\x84\x88\x11\x00\x00H\xb9MediaPlaH3\nI\xb9layPauseL3J\x06I\t\xc9\x0f\x84\xc7\x11\x00\x00H\xb9MediaTraH3\nI\xb9rackNextL3J\x06'
[Pause] VA=0x1426eefdf sec=.rdata off=0x2efdf ctx=b' / PlacePick BlockShape Wheel\x003Drop ItemPauseChat\x009Command ChatPlayer ListZoom (Hold)'
[Pause] VA=0x14272a7d9 sec=.rdata off=0x6a7d9 ctx=b'tractEscapeFnFnLockPrintScreenScrollLockPauseBrowserBackBrowserFavoritesBrowserForwar'
[Sneak] VA=0x1426e75bb sec=.rdata off=0x275bb ctx=b'ngIce gripSofter landingsFaster climbingSneak safely at edgesWarm lightFire protectio'
[Sneak] VA=0x1426eef95 sec=.rdata off=0x2ef95 ctx=b'ove LeftMove BackMove RightJump / Fly UpSneak / Fly Down\x00=Attack / MineUse / PlacePic'
[Sneak] VA=0x14270490b sec=.rdata off=0x4490b ctx=b'ngIce gripSofter landingsFaster climbingSneak safely at edgesWarm lightFire protectio'
[Sprint] VA=0x1426f7a7c sec=.rdata off=0x37a7c ctx=b'\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\xa3yoB\x01\x00\x00\x00\x08\x00\x00\x00\x00\x00\x00\x00Browse ItemsSprintDropBreakPick UpSeal LetterAdd BottleOpe'
[Sprint] VA=0x1427695d7 sec=.rdata off=0xa95d7 ctx=b' a New World",\n    "Drop": "Drop",\n    "Sprint": "Sprint",\n    "Block (player)": "Bloc'
[Sprint] VA=0x1427695e1 sec=.rdata off=0xa95e1 ctx=b'ld",\n    "Drop": "Drop",\n    "Sprint": "Sprint",\n    "Block (player)": "Block",\n    "F'
[Perspective] VA=0x142f16700 sec=.rdata off=0x856700 ctx=b'`Err` value\x00\x00\x00\x00\x00\xf0e\xf1B\x01\x00\x00\x00\\\x00\x00\x00\x00\x00\x00\x00q\x05\x00\x00\x0e\x00\x00\x00PerspectiveLinearFlatPerVertex\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x08\x00\x00\x00\x00\x00\x00\x00\x08\x00\x00'
[Perspective] VA=0x142f1a41b sec=.rdata off=0x85a41b ctx=b'\x00\x00\x00\x00\x00P\xb9\xb7A\x01\x00\x00\x00ResourceErrorIdenttypelabelPerspectiveLinearFlatPerVertexCenterCentroidSampleF'
[Perspective] VA=0x142f34000 sec=.rdata off=0x874000 ctx=b'\xe0\xe6\xbfA\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x08\x00\x00\x00\x00\x00\x00\x00\x08\x00\x00\x00\x00\x00\x00\x00\x80\xe7\xbfA\x01\x00\x00\x00PerspectiveLinearFlatPerVertexCenterCentroidSampleF'
[Third] VA=0x1426fc0f3 sec=.rdata off=0x3c0f3 ctx=b'BBR.##RRYRB..#B#BRR.BB.B.R.YBB#S.YB#RB##Third BeatEvery third step must be circle#.#B'
[Third] VA=0x1427c9cba sec=.rdata off=0x109cba ctx=b' here": "Things fall slowly here",\n    "Third Beat": "Third Beat",\n    "Thirsting Run'
[Third] VA=0x1427c9cc8 sec=.rdata off=0x109cc8 ctx=b's fall slowly here",\n    "Third Beat": "Third Beat",\n    "Thirsting Run": "Thirsting '
[Orbit] VA=0x14279b148 sec=.rdata off=0xdb148 ctx=b'ash Spark": "Leash Spark",\n    "Leashed Orbit": "Leashed Orbit",\n    "Leather": "Leat'
[Orbit] VA=0x14279b159 sec=.rdata off=0xdb159 ctx=b'h Spark": "Leash Spark",\n    "Leashed Orbit": "Leashed Orbit",\n    "Leather": "Leather",\n    "Leathe'
[Orbit] VA=0x1427a83c4 sec=.rdata off=0xe83c4 ctx=b'n the Rock": "Orange in the Rock",\n    "Orbiting Sky Lanterns": "Orbiting Sky Lantern'
[Zoom] VA=0x1426ef001 sec=.rdata off=0x2f001 ctx=b'p ItemPauseChat\x009Command ChatPlayer ListZoom (Hold)Camera ViewIsometric ViewRotate V'
[Zoom] VA=0x1426ef046 sec=.rdata off=0x2f046 ctx=b'ic ViewRotate View LeftRotate View RightZoom View / Floor Up\x00NZoom View / Floor Down'
[Zoom] VA=0x1426ef05c sec=.rdata off=0x2f05c ctx=b'tRotate View RightZoom View / Floor Up\x00NZoom View / Floor Down\x00MMap Zoom In\x00^Map Zoo'
[Aim] VA=0x1426f2e7d sec=.rdata off=0x32e7d ctx=b'sStand on woodEnd, flight offBreak steelAim past ropeUnder cartRe-enter /testto res'
[Aim] VA=0x14277412a sec=.rdata off=0xb412a ctx=b' {}. Come back when you\'ve more.",\n    "Aim a precise hit along an open fence line '
[Aim] VA=0x14277417d sec=.rdata off=0xb417d ctx=b'while keeping ordinary line-of-sight": "Aim a precise hit along an open fence line '
[Stance] (no hits)
[Camera] VA=0x1426e8eb5 sec=.rdata off=0x28eb5 ctx=b'bbingInvert MouseDiagnosticsControl TipsCamera SmoothingFontRestart the game to apply '
[Camera] VA=0x1426ef00c sec=.rdata off=0x2f00c ctx=b'Chat\x009Command ChatPlayer ListZoom (Hold)Camera ViewIsometric ViewRotate View LeftRotat'
[Camera] VA=0x142714364 sec=.rdata off=0x54364 ctx=b'vas_3x2Long Canvas (3x2)paperPapercameraCameraphotoPhotomapMapbucketBucketbucket_water'
[Free camera] (no hits)
[Home key] (no hits)
[KeyH] VA=0x14085c4d7 sec=.text off=0x85b4d7 ctx=b'\x00\x00\x81:KeyE\x0f\x84\xec\t\x00\x00\x81:KeyF\x0f\x84:\n\x00\x00\x81:KeyG\x0f\x84\x7f\n\x00\x00\x81:KeyH\x0f\x84\xc4\n\x00\x00\x81:KeyI\x0f\x84\t\x0b\x00\x00\x81:KeyJ\x0f\x84E\x0b\x00\x00\x81:KeyK\x0f\x84o\x0b'
[KeyH] VA=0x140cfcaca sec=.text off=0xcfbaca ctx=b'\x04A\x81\xf1ey\x00\x00A\t\xc9uG\xc6@\x01\x02\xeb}\x81:Lootu9\xc6@\x01\x03\xeboH\xb9SmallKeyH9\ntVH\xb9TreasureH9\ntMH\xb9RecoveryH9\nu\x06\xc6@\x01\x05\xeb<'
[KeyH] VA=0x14272a4fd sec=.rdata off=0x6a4fd ctx=b'ntlRoIntlYenKeyAKeyBKeyCKeyDKeyEKeyFKeyGKeyHKeyIKeyJKeyKKeyLKeyMKeyNKeyOKeyPKeyQKeyR'

== STEP 2: key-name table (.rdata array of (ptr,len) pairs) ==
KEY-NAME TABLE VA=0x14272a990 .. VA=0x14272b5b0 count=194 keylike=71
first 80 strings (index: name):
    0:Backquote          1:Backslash          2:BracketLeft        3:BracketRight    
    4:Comma              5:Digit0             6:Digit1             7:Digit2          
    8:Digit3             9:Digit4            10:Digit5            11:Digit6          
   12:Digit7            13:Digit8            14:Digit9            15:Equal           
   16:IntlBackslash     17:IntlRo            18:IntlYen           19:KeyA            
   20:KeyB              21:KeyC              22:KeyD              23:KeyE            
   24:KeyF              25:KeyG              26:KeyH              27:KeyI            
   28:KeyJ              29:KeyK              30:KeyL              31:KeyM            
   32:KeyN              33:KeyO              34:KeyP              35:KeyQ            
   36:KeyR              37:KeyS              38:KeyT              39:KeyU            
   40:KeyV              41:KeyW              42:KeyX              43:KeyY            
   44:KeyZ              45:Minus             46:Period            47:Quote           
   48:Semicolon         49:Slash             50:AltLeft           51:AltRight        
   52:Backspace         53:CapsLock          54:ContextMenu       55:ControlLeft     
   56:ControlRight      57:Enter             58:SuperLeft         59:SuperRight      
   60:ShiftLeft         61:ShiftRight        62:Space             63:Tab             
   64:Convert           65:KanaMode          66:Lang1             67:Lang2             
   68:Lang3             69:Lang4             70:Lang5             71:NonConvert      
   72:Delete            73:End               74:Help              75:Home            
   76:Insert            77:PageDown          78:PageUp            79:ArrowDown       

== STEP 3: key-name table entries at target indexes ==
  code 0x72 (114) -> Escape
  code 0xa1 (161) -> F3
  code 0xa3 (163) -> F5
  code 0x23 ( 35) -> KeyQ
  code 0x24 ( 36) -> KeyR
  code 0x50 ( 80) -> ArrowLeft

== STEP 3b: game keybind table (base 0x1426ef148, stride 0x28, +0x10 device, +0x11 code) ==
count field compared with 0x29 (42 entries). Entries (action | device | code | key name):
  [ 0] Move Forward             | keyboard | 0x29 | KeyW
  [ 1] Move Left                | keyboard | 0x13 | KeyA
  [ 2] Move Back                | keyboard | 0x25 | KeyS
  [ 3] Move Right               | keyboard | 0x16 | KeyD
  [ 4] Jump / Fly Up            | keyboard | 0x3e | Space
  [ 5] Sneak / Fly Down         | keyboard | 0x3c | ShiftLeft
  [ 6] Attack / Mine            | device=1 | 0x00 | (not a key: button index)
  [ 7] Use / Place              | device=1 | 0x01 | (not a key: button index)
  [ 8] Pick Block               | device=1 | 0x02 | (not a key: button index)
  [ 9] Shape Wheel              | keyboard | 0x32 | AltLeft
  [10] Drop Item                | keyboard | 0x23 | KeyQ
  [11] Inventory                | keyboard | 0x17 | KeyE
  [12] Map                      | keyboard | 0x1f | KeyM
  [13] Pause                    | keyboard | 0x72 | Escape
  [14] Chat                     | keyboard | 0x26 | KeyT
  [15] Command Chat             | keyboard | 0x31 | Slash
  [16] Press to Talk            | keyboard | 0x28 | KeyV
  [17] Player List              | keyboard | 0x3f | Tab
  [18] Zoom (Hold)              | keyboard | 0x15 | KeyC
  [19] Camera View              | keyboard | 0xa3 | F5
  [20] Isometric View           | keyboard | 0x24 | KeyR
  [21] Rotate View Left         | keyboard | 0x50 | ArrowLeft
  [22] Rotate View Right        | keyboard | 0x51 | ArrowRight
  [23] Zoom View / Floor Up     | keyboard | 0x52 | ArrowUp
  [24] Zoom View / Floor Down   | keyboard | 0x4f | ArrowDown
  [25] Map Zoom In              | keyboard | 0x0f | Equal
  [26] Map Zoom Out             | keyboard | 0x2d | Minus
  [27] Previous Hotbar Slot     | device=2 | 0x00 | (not a key: button index)
  [28] Next Hotbar Slot         | device=3 | 0x00 | (not a key: button index)
  [29] Hotbar Slot 1            | keyboard | 0x06 | Digit1
  [30] Hotbar Slot 2            | keyboard | 0x07 | Digit2
  [31] Hotbar Slot 3            | keyboard | 0x08 | Digit3
  [32] Hotbar Slot 4            | keyboard | 0x09 | Digit4
  [33] Hotbar Slot 5            | keyboard | 0x0a | Digit5
  [34] Hotbar Slot 6            | keyboard | 0x0b | Digit6
  [35] Hotbar Slot 7            | keyboard | 0x0c | Digit7
  [36] Hotbar Slot 8            | keyboard | 0x0d | Digit8
  [37] Hotbar Slot 9            | keyboard | 0x0e | Digit9
  [38] Toggle HUD               | keyboard | 0x9f | F1
  [39] Screenshot               | keyboard | 0xa0 | F2
  [40] Debug Info               | keyboard | 0xa1 | F3
  [41] Fullscreen               | keyboard | 0xa9 | F11

== STEP 4: README.txt / portable.txt ==
--- C:\Users\User\AppData\Local\Programs\Pebble\README.txt (1185 bytes) ---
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
--- C:\Users\User\AppData\Local\Programs\Pebble\portable.txt (3 bytes) ---
  zip

== STEP 5: UTF-16LE strings in .rdata containing Control/Shift (max 10) ==
  (no hits)

== STEP 6: imports ==
DLL USER32.dll
  GetAsyncKeyState IAT=0x14341cbf8
  GetKeyState IAT=0x14341cc10
  GetKeyboardState IAT=0x14341cc20
  GetRawInputData IAT=0x14341cc30
  MapVirtualKeyExW IAT=0x14341cc90
  MapVirtualKeyW IAT=0x14341cc98
  MsgWaitForMultipleObjectsEx IAT=0x14341ccb0
  RegisterRawInputDevices IAT=0x14341ccc0
  ToUnicode IAT=0x14341cd38
  ToUnicodeEx IAT=0x14341cd40
DLL imm32.dll (no matching functions)
DLL user32.dll
  PeekMessageW IAT=0x14341d348
DLL user32.dll (no matching functions)

TOTAL LINES: 190
```

## Notes on method / deviations
- STEP 2 of the task asked for a run of NUL-separated key-name strings. No such NUL-separated run
  exists: the key names are Rust `&str` literals packed without terminators in `.rdata`
  (`0x14272a458`..`0x14272a994`), and the code indexes them through a 194-entry `(&str)` array at
  `0x14272a990`. The script therefore searches for the `(ptr,len)` array instead.
- STEP 1 needles were searched in all sections with exactly 40 bytes of context each side, max 3
  hits per needle.
- The `0x72`/`0xa1`/`0xa3`/`0x23`/`0x24`/`0x50` codes correspond to keyboard keys; entries with
  `device=1` are mouse buttons 0/1/2 (Attack/Mine, Use/Place, Pick Block) and `device=2/3` are the
  Previous/Next Hotbar Slot bindings (code `0x00`), so those are not keyboard codes.
- Ruled out: Windows virtual-key codes, scancodes, ASCII, and UTF-16LE key-name tables (STEP 5 no hits).
- Unverified: the enum-to-winit-KeyCode conversion function itself (which Rust fn produces the
  discriminant from a winit event) was not located/decompiled; the mapping is proven from the
  key-name array and the code-indexed jump-table handler at `0x1408517e0`/`0x14271a8d0`.
