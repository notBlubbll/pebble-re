# Clientside patch details

Technical notes, patch addresses, behavior and cave layout for the built-in
clientside mods on **Pebble build 2026121602**.

- Target executable:
  `D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe`
  (45,645,824 bytes, image base `0x140000000`), SHA-256
  `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`.
- The Python patchers are still named `*_1207.py` (historical filenames), but
  every patcher in the current set targets 2026121602. Build 2026121207
  (`8ade0046...5610`) is only the historical baseline; the obsolete
  `summon_unlock_1207.py` is still pinned to it and is not loaded.
- The names below are the built-in Python mods from
  `build_pbmod.default_mods`; `.pbmod` is only an optional export format.
- The current default set is **15 mods / 93 patches**; `mods\launch.cmd --dry-run`
  verifies it against the installed build. `full-illumination` is archived
  (1 patch, off by default, opt in with `--archived`).
- Memory patching is the default: the installed executable is read, never
  modified, and the patches are applied to the suspended child's mapped image.

| mod | version | patches | cave(s) |
|---|---:|---:|---|
| `creative-unlocker` | 1.3.0 | 24 | none (scalar patches) |
| `test-realm` | 0.1.0 | 1 | none |
| `v-trigger` | 0.3.0 | 2 | PE headers `0x140000318`, 102 B |
| `tp-command` | 0.2.0 | 2 | `.reloc` tail `0x142B8E800`, 252 B |
| `god-mode` | 0.4.0 | 3 | `.reloc` tail `0x142B8E910`, 412 B |
| `speed-command` | 0.2.0 | 5 | `.tls` `0x142B66010`, 417 B |
| `slash-prefix` | 0.6.4 | 16 | `.xdata` `0x142B5E640`; `.idata` `0x142B6525C`; `.rsrc` `0x142B75580`; `.reloc` tail `0x142B8EB00` / `0x142B8EB98` / `0x142B8EC60` |
| `pose-motion` | 0.1.0 | 1 | none |
| `tpa-unlocker` | 1.2.0 | 6 | none |
| `chat-channels` | 0.1.0 | 1 | none |
| `chat-notice` | 0.2.8 | 8 | `.reloc` `0x142B8E794`, 106 B; `.rdata` helper `0x14262E440`, right-click nop `0x14262E4A6`, snowman `0x14262E500`, immune `0x14262E5D0` |
| `styled-chat-format` | 0.3.0 | 9 | `.rdata` `0x14262DF00`, 544 B; gradient palette stub `0x14278ED7F` |
| `online-list-style` | 0.1.0 | 5 | `.text` `0x1422A3F70`, 98 B; `.data` `0x14233B3B0`, 8 B |
| `night-vision` | 1.0.0 | 5 | `.data` tail `0x14233B3B8`, 71 B; hook `0x1402D92B1`; duration constant `0x1423470E0`; `.data` header `0x1D4`; `.bss` VirtualSize `0x258` (state at `0x142B5F580`) |
| `summon-1602` | 0.2.0 | 3 | `.rdata` `0x14262E120`, 461 B; table `0x14266A3C0`, 373 B |

Archived (not in `default_mods`): `full-illumination` 0.1.0, 1 patch (in-place
WGSL text patch, opt in with `--archived`).

### `night-vision` (Hall automatic Night Vision)

- Hook `0x1402D92B1` (8 bytes, `movss [rsi+0x145F0], xmm1`) is the per-tick
  player-update store immediately before `slash-prefix`'s tick hook at
  `0x1402D92B9`; the 71-byte stub at `.data` tail `0x14233B3B8` (after
  `online-list-style`'s 8-byte colour globals) executes the original store,
  counts ticks in a 16-bit state at extended `.bss` `0x142B5F580`, and when in
  the Hall (`client+0x8570 == 1`) calls the client's effect apply routine
`0x1401AB430(client, 4)` twice every 1799 ticks (~30 s). The first call adds
  Night Vision when missing; the second raises its duration to 60 s via the
  generic effect refresh ceiling constant at `0x1423470E0` patched from 8.0 s
  to 60.0 s. Leaving the Hall resets the counter so the next Hall entry applies
  immediately.
- `.data` header characteristics `0x1D4` get the executable bit
  (`0xC0000040` -> `0xE0000040`); `.bss` VirtualSize `0x258` grows from `0x560`
  to `0x600` so the zero-filled writable state exists. Effect id 4 is the
  client's Night Vision effect (`ui/effect_night`), rendered by the normal
  effect icon/brightness path.

## `creative-unlocker` - local command and creative-inventory gates

Version 1.3.0, 24 same-length byte patches, no stub. Every original byte is
asserted before it is replaced.

### Dispatcher gates (8)

| patch | VA | original | replacement |
|---|---|---|---|
| `operator-block-creative` | `0x14006D25D` | `75 47` | `90 90` |
| `operator-block-flag` | `0x14006D266` | `74 3E` | `90 90` |
| `day-night-creative` | `0x14006D532` | `74 30` | `EB 30` |
| `time-weather-mode` | `0x14006D562` | `74 31` | `90 90` |
| `time-weather-permission` | `0x14006D56D` | `75 26` | `90 90` |
| `visit-mirror` | `0x14006D8EF` | `0F 84 E0 13 00 00` | `90 90 90 90 90 90` |
| `local-dispatch-in-test-realm` | `0x14006D58F` | `0F 84 CF 00 00 00` | `E9 D0 00 00 00 90` |
| `time-set-permission` | `0x1400E4984` | `74 31` | `90 90` |

These are the dispatcher's local-state gates in `0x14006CF30` (plus the
`/time set` function `0x1400E4610`). The fields they read are
`client+0xB550` (creative/operator mode), `client+0xB552` (operator flag),
`client+0x8130` (time permission) and `client+0x8568` (Magic Mirror
capability, `/visit`). The `/day`/`/night` patch turns the `je` into a `jmp` to
keep its target; the test-realm patch does the same for the restricted local
branch. Nothing here grants server permission: gated commands still send the
same request and the server still decides.

### Creative-inventory gates (14) and hard denies (2)

The creative give path is function `0x1403B70E0`
(`.pdata 0x1403B70E0..0x1403B74D0`). Its 14 conditional branches all target the
silent deny block `0x1403B71DC` (`mov byte [rsi+0x1C], 0xFF`); NOPing them lets
the item path run without the live-world/test-realm/state preconditions.

| # | VA | original | # | VA | original |
|---|---|---|---|---|---|
| 1 | `0x1403B7135` | `0F 85 A1 00 00 00` | 8 | `0x1403B7189` | `75 51` |
| 2 | `0x1403B7142` | `0F 84 94 00 00 00` | 9 | `0x1403B7192` | `75 48` |
| 3 | `0x1403B714F` | `0F 85 87 00 00 00` | 10 | `0x1403B719E` | `75 3C` |
| 4 | `0x1403B715C` | `75 7E` | 11 | `0x1403B71AA` | `74 30` |
| 5 | `0x1403B7168` | `75 72` | 12 | `0x1403B71B3` | `75 27` |
| 6 | `0x1403B7174` | `75 66` | 13 | `0x1403B71BC` | `74 1E` |
| 7 | `0x1403B7180` | `75 5A` | 14 | `0x1403B71C5` | `74 15` |

Every branch is replaced by NOPs of the same length. Gate 10 checks the
server/realm address string against `.creative-test:` (`0x1406C4060`), so even
an operator is normally refused outside that realm.

The item check after the gates is a native range check over the 749-entry
catalogue at `0x142576F98` (0x60-byte records, ids 1..749):
`lea eax,[r15-0x2EE]; movzx eax,ax; cmp eax,0xFD13; jae give`. The 1207
206-entry whitelist jump table no longer exists, so there is no item-arm patch.
Two catalogue ids are still hard-denied after the range check and are NOPed:

| patch | VA | original | id |
|---|---|---|---|
| `creative-inventory-hard-deny-1` | `0x1403B722D` | `74 AD` | 314 `MINECART` |
| `creative-inventory-hard-deny-2` | `0x1403B7236` | `74 A4` | 637 `WIZARD_HAT` |

Forcing these gates means the give arm can run without its usual container,
realm and save preconditions; an inventory or save inconsistency is possible.
Keep a copied save root and do not point this at an account or world you care
about.

## `test-realm` - `/test` owner gate (unverified)

Version 0.1.0, 1 patch:

| patch | VA | original | replacement |
|---|---|---|---|
| `test-realm-owner-gate` | `0x14016B790` | `75 14` | `90 90` |

The `/test` handler `0x14016B780` (called from the dispatcher arm at
`0x14006D65A`) checks the owner byte `client+0x8030`, whose only writer is the
internal `PBTEST` v4 event (`0x14034F807`). NOPing the branch falls through into
the local realm-switch preparation instead of returning early.

This mod is kept separate because the switch saves, swaps and restores realm
state locally and its return path has never been exercised in a real client.
It is included in the default set, but use it only with a throwaway profile.

## `v-trigger` - experimental `/v` trigger

Version 0.3.0, 2 patches. The stub uses PE header slack at file offset `0x318`
(VA `0x140000318`): `SizeOfHeaders` is `0x400`, so `0xE8` bytes are available
and `0x82` remain after the 102-byte stub. The hook is the dispatcher v-route.

| patch | location | original | replacement |
|---|---|---|---|
| `stub` | file offset `0x318` (VA `0x140000318`) | 102 zero bytes | 102-byte stub |
| `hook` | `0x14006CF7C` | `41 83 BC 24 28 83 00 00 FF 0F 84 AD 12 00 00` | `E9 97 33 F9 FF 90 90 90 90 90 90 90 90 90 90` |

The stub replays the original `cmp dword [r12+0x8328],-1` / `je` (offline at
`0x14006E238`, connected resume at `0x14006CF8B`), then accepts exactly the
two-byte token `/v` (case-insensitive). It builds a ping message at
`[rsp+0x80]` (variant `0x48`, nonce `0x504256414E495348`), calls the send
wrapper `0x1406BF720` with `rcx = client+0x41F0`, and jumps to the shared
dispatcher return `0x14006ECD5`. The proxy and emulator read the reserved
nonce as a private vanish toggle. The trigger path is experimental and
unverified in a real client.

## `tp-command` - coordinate teleport without a client gate

Version 0.2.0, 2 patches. The hook is on the chat-submit path at
`0x14003FB60`, before the client splits slash text from plain chat.

| patch | location | original | replacement |
|---|---|---|---|
| `stub` | `0x142B8E800` (`.reloc` mapped zero tail) | 252 zero bytes | 252-byte stub |
| `hook` | `0x14003FB60` | `83 B8 28 83 00 00 FF 0F 84 29 1B 00 00` | `E9 9B EC B4 02 90 90 90 90 90 90 90 90` |

The stub replays the connection-state compare and the `rdi`/`/` checks, then
parses the trimmed text: leading `.` or `/`, `tp ` case-insensitively, length at
least 5, and the remaining text split on spaces/tabs into up to three argument
slices. It calls the client's coordinate-teleport routine `0x14006F1C0` with
`rcx` = client (taken from `rax` at the hook), `rdx` = token array and
`r8d = 3`. That routine accepts `x y z` and `~`/`^` relative coordinates,
applies the client's own bounds/flooring, writes position/previous position,
zeroes velocity and resets the `0x348`-byte state block at `client+0x80`. The
client then streams its new pose upstream as normal movement.

Every other line follows the original branch (plain chat, or the slash
dispatcher for `/`), so invalid `.tp` forms still reach the proxy's usage reply.
No server permission is granted; the client position is authoritative and is
sent as pose data.

## `god-mode` - `.godmode`/`.god` damage immunity and `.heal`

Version 0.4.0, 3 patches sharing one 412-byte stub at `0x142B8E910` in the
`.reloc` mapped zero tail.

| patch | location | original | replacement |
|---|---|---|---|
| `stub` | `0x142B8E910` | 412 zero bytes | 412-byte stub |
| `chat-hook` | `0x14003FB6D` | `48 85 FF 74 0A` | `E9 9E ED B4 02` |
| `damage-hook` | `0x1402A2BD0` | `41 57 41 56 41 55` | `E9 77 BE 8E 02 90` |

The chat hook is the connected plain-chat path (`test rdi,rdi; je ...`) after
`tp-command`'s hook. The stub matches `.godmode`, `/godmode`, `.god`, `/god`,
`.heal` and `/heal` case-insensitively and tolerates trailing spaces or words.
`.godmode`/`.god` toggles the flag byte at `stub+0x19B` and prints
`God mode enabled.` / `God mode disabled.` through the local chat printer
`0x1402C37B0`; `.heal` calls the max-health routine `0x1400CF400`, writes the
result to `client+0x145A4` and prints `Healed.`. Both lines are consumed locally.

The damage hook jumps to `stub+0x13C` from the local damage/death function
`0x1402A2BD0`. If the flag is set, or the realm discriminant `client+0x8570`
is 1 (Hall), the stub returns immediately, skipping health loss, knockback,
hurt cooldown and death. Otherwise it replays the three overwritten pushes and
resumes at `0x1402A2BD6`. The Hall exemption applies even when the flag is off.

## `speed-command` - `.speed 1-5` and automatic Hall speed

Version 0.2.0, 5 patches. The 417-byte stub lives in `.tls` padding at
`0x142B66010`; the patcher raises `.tls` VirtualSize to its raw size and marks
the section executable.

| patch | location | original | replacement |
|---|---|---|---|
| `map-tls-padding` | file offset `0x2A8` (section header +8) | `10 00 00 00` (vsize `0x10`) | `00 02 00 00` (`0x200`) |
| `tls-executable` | file offset `0x2C4` (section header +0x24) | `40 00 00 C0` | `40 00 00 E0` (`\|= 0x20000000`) |
| `stub` | `0x142B66010` | 417 zero bytes | 417-byte stub |
| `chat-hook` | `0x14003FB72` | `41 80 3F 2F 0F 84 2D 1B 00 00` | `E9 99 64 B2 02 90 90 90 90 90` |
| `stat-hook` | `0x1402D92A9` | `F3 0F 11 86 EC 45 01 00` | `E9 A2 CE 88 02 90 90 90` |

The chat hook matches `.speed <1-5>` / `/speed <1-5>` (case-insensitive,
optional trailing space or tab). Valid commands are admin-only: the stub checks
`client+0xB550`; non-admins fall through so the local server can answer
`Speed is admin-only.`. On success it stores the multiplier at `stub+0xF0`,
prints `Speed set.` and consumes the line.

The stat hook replaces `movss [rsi+0x145EC],xmm0` immediately after
`call 0x1402B7310` (the routine that adds the Boots of Swiftness `+0.25` and
clamps to 0.25..1.5). The stub multiplies `xmm0` by the factor before the
store, so the Equipment speed readout and actual movement scale together; the
companion store at `0x1402D92B1` (`[rsi+0x145F0]`) is untouched and is the
resume point.

The stat hook also tracks the realm discriminant `client+0x8570` (1 = Hall).
On a realm change it sets the factor to 2x in the Hall and 1x elsewhere; a
manual admin value persists until the next realm change. The multiplier resets
when the client restarts.

## `slash-prefix` - `/` as the custom-command prefix

Version 0.6.4, 16 patches. The main 411-byte stub is in `.xdata` padding at
`0x142B5E640`; the other stubs are in `.idata` (`0x142B6525C`, `0x142B65359`),
`.rsrc` (`0x142B75580`) and the `.reloc` mapped zero tail (`0x142B8EB00`,
`0x142B8EB98`, `0x142B8EC60`). Section virtual sizes are raised to raw sizes and
the code sections are marked executable. The hook at `0x14003FB58` replaces
`mov rdi,[rsp+0x680]`; the main stub starts with that displaced load and
rewrites the line before the dot-command hooks (tp, god-mode, speed) run.

The `//` WorldEdit routing is a launch mode, selected by
`--worldedit-routing <auto|local|server>` (`auto` follows the preset:
`--local` -> local, `--proxy` or any non-emulator server -> server). In
`local` mode the stub shifts `//x` to `/x` and the `.rsrc` helper rewrites the
four WorldEdit forms to dot commands. In `server` mode the same 16 patches are
applied but two stubs differ: the main stub's shift block becomes
`mov rax,[rsp+0x70]; jmp 0x14003FB60` (the text and length are untouched), and
the WorldEdit router becomes an inert `mov rcx,[rsp+0x70]; jmp 0x1400416AE`
(replay + resume). The `.rsrc` helper is therefore unreachable in server mode
and `//pos1` reaches the server's own WorldEdit verbatim.

| patch | location | original | replacement |
|---|---|---|---|
| `map-xdata-padding` | file offset `0x230` | `40 B6 1B 00` (`0x1BB640`) | `00 B8 1B 00` (`0x1BB800`) |
| `xdata-executable` | file offset `0x24C` | `40 00 00 40` | `40 00 00 60` (`\|= 0x20000000`) |
| `stub` | `0x142B5E640` | 411 zero bytes | 411-byte main stub |
| `map-idata-padding` | file offset `0x280` | `5C 52 00 00` (`0x525C`) | `00 54 00 00` (`0x5400`) |
| `idata-executable` | file offset `0x29C` | `40 00 00 40` | `40 00 00 60` |
| `spawn-stub` | `0x142B6525C` | 253 zero bytes | `/spawn` stub |
| `gold-stub` | `0x142B65359` | 100 zero bytes | `/gold` stub |
| `map-rsrc-padding` | file offset `0x2D0` | `80 E5 00 00` (`0xE580`) | `00 E6 00 00` (`0xE600`) |
| `rsrc-executable` | file offset `0x2EC` | `40 00 00 40` | `40 00 00 60` |
| `worldedit-stub` | `0x142B75580` | 127 zero bytes | `//pos1` `//pos2` `//set` `//undo` rewrite |
| `slash-we-replace` | `0x142B8EB98` | 143 zero bytes | `//replace` `//copy` `//paste` router stub |
| `slash-we-replace-hook` | `0x1400416A9` | `48 8B 4C 24 70` | `E9 <rel32 to 0x142B8EB98>` |
| `clear-stub` | `0x142B8EB00` | 152 zero bytes | `/clearchat`, `/cc`, `/cls` helper |
| `spawn-helper` | `0x142B8EC60` | 928 zero bytes | `/setspawn`, `/spawnpoint`, `/hub`, `/spawn` wrapper, `/fly`, tick snap |
| `tick-hook` | `0x1402D92B9` | `48 8D 8C 24 90 02 00 00` | `E9 C2 5B 8B 02 90 90 90` |
| `hook` | `0x14003FB58` | `48 8B BC 24 80 06 00 00` | `E9 E3 EA B1 02 90 90 90` |

Anchors and client fields used by the stubs:

| anchor / field | value |
|---|---|
| `HOOK` | `0x14003FB58` |
| `CONTINUE` (tp hook) | `0x14003FB60` |
| `TICK_HOOK` / `TICK_RESUME` | `0x1402D92B9` / `0x1402D92C1` |
| `DISPATCHER` | `0x14006CF30` |
| `MODE_APPLY` | `0x14031E5D0` |
| `PRINTER` | `0x1402C37B0` |
| `EPILOGUE` | `0x140046DB7` |
| `/clearchat` string | `0x1425119E8` |
| fly capability / toggle | `client+0x14DF5` / `client+0x1460B` |
| coins | `client+0x12F68` |
| spawn (canonical) | `client+0x1474C` (z `0x14754`) |
| spawn (respawn copy) | `client+0x14404` (z `0x1440C`) |
| Hall spawn / pending snap | `helper+0x300` / `helper+0x310` |
| realm discriminant | `client+0x8570` |
| spectator flag | `client+0xB551` |

Behaviour:

- `/foo ...` becomes `.foo ...` and continues through the normal dot chain
  (`.tp`, `.godmode`/`.god`, `.heal`, `.speed`, proxy dot commands). For
  example `/d <item>` becomes `.d <item>`.
- `//foo ...` in **local routing** has one leading `/` stripped in place, so
  the stock slash dispatcher receives `/foo ...`. `//pos1`, `//pos2`,
  `//set <block>` and `//undo [count]` are rewritten to `.pos1`, `.pos2`,
  `.set <block>` and `.undo [count]` by the `.rsrc` stub so the local server's
  WorldEdit dot commands run; other `//` commands stay vanilla.
  `//replace <from> <to>` is routed to `.replace <from> <to>` by the separate
  `.reloc` tail stub, which hooks the stock slash-dispatch entry
  `0x1400416A9` (`mov rcx,[rsp+0x70]`): at that point a leading `/` can only
  come from the `//` shift, so the stub matches the exact token `replace`
  (case-insensitive, followed by space/tab/end of line), rewrites the first
  byte to `.` and jumps back to the plain-chat path `0x14003FB7C`; anything
  else re-executes the displaced load and resumes at `0x1400416AE`.
- In **server routing** (`--proxy`, official server, or any non-emulator
  server) every `//...` line is left completely untouched - no shift, no dot
  rewrite, no replace router - so the stock client sends `//pos1` and friends
  verbatim to the server's own WorldEdit. Single-slash `/foo` -> `.foo` and
  all the direct commands below still apply.
- `/c` and `/s` (exactly) switch the local game mode by calling `0x14031E5D0`
  with creative or survival and clearing the spectator flag `client+0xB551`.
  `/s <mob ...>` still becomes `.s <mob ...>`.
- `/fly` checks the fly capability `client+0x14DF5`: when set it toggles
  `client+0x1460B` and prints `Flying.` / `Landed.`; otherwise it prints
  `You can't fly here.`. The line is consumed either way (the stock `/fly`
  command is gone in 1602).
- `/clearchat` is left to the stock handler. `/cc` and `/cls` call the stock
  slash dispatcher with `/clearchat` directly.
- `/gold <n>` parses a decimal amount, writes it to `client+0x12F68` and prints
  `Gold set.`.
- `/spawn` resets position/previous position/velocity and clears the
  `0x348`-byte state block at `client+0x80` from the canonical spawn
  (`0x1474C`/`0x14754`), or from the Hall spawn when `client+0x8570 == 1`, then
  prints `Respawned.`.
- `/setspawn` and `/spawnpoint` copy the current position to the canonical
  spawn (`0x1474C`), the respawn copy (`0x14404`) and the Hall spawn in the
  helper (`helper+0x300`), then continue as `.setspawn` / `.spawnpoint` so the
  local server persists it and prints the confirmation.
- `/hub` arms the pending word at `helper+0x310` with a bounded tick count
  (`ARM_TICKS`, 600) and becomes `.hub`; the proxy maps `.hub` to the normal
  Hall join (the local server also handles it). The tick hook runs right after
  the speed stat store: while the pending word is set and the realm is Hall it
  drains one tick from the counter, then - if the position differs from the
  Hall spawn - snaps position/previous position to the Hall spawn, zeroes
  velocity and clears the counter. It never touches the look fields, and the
  bounded counter means a stale arm expires instead of pinning the player.
- `/summon ...` is rewritten to `.s ...`, which `summon-1602` handles for
  known 1602 mob names/ids; `.s item ...` still falls through as plain chat to
  the proxy's summon-item mirror.
- Remaining commands are generic rewrites for the proxy/local server, e.g.
  `/home` -> `.home`, `/join` -> `.join`, `/time`, `/day`, `/day-on`,
  `/day-off`, `/night`, `/tpa`, `/tpaccept`, `/tpdeny`.

The Hall spawn default is `70.7053, 65.0, 64.4698`. `load_hall_spawn()` reads
`_re/state/hall/spawn.json` when available and bakes the coordinates into the
helper at `helper+0x300`.

## `tpa-unlocker` - Magic Mirror gates for `/tpa`, `/visit`, `/home`, friends panel

Version 1.2.0, 6 patches, no stub. The mirror capability is `client+0x8568`
and the home mirror state is `client+0x8570`. The `/visit` dispatcher gate
`0x14006D8EF` is already NOPed by `creative-unlocker`, so it is deliberately
not repeated here.

| patch | VA | original | replacement |
|---|---|---|---|
| `tpa-mirror-gate` | `0x1400E655E` | `74 0A` | `90 90` |
| `tpa-send-helper-mirror-gate` | `0x1400E6A72` | `75 18` | `EB 18` |
| `visit-helper-mirror-gate` | `0x1400E6C1D` | `80 B9 68 85 00 00 01 75 22` | 9 x `90` |
| `home-mirror-gate` | `0x14006E1F7` | `74 19` | `EB 19` |
| `friends-panel-mirror-flag` | `0x14036DDAE` | `0F B6 AE 68 85 00 00` | `BD 01 00 00 00 90 90` |
| `friends-panel-mirror-gate` | `0x1403717CB` | `80 B9 68 85 00 00 00` | `80 B9 68 85 00 00 FF` |

The 1207 `/tpa` offline-branch gate is merged in 1602: the handler
`0x1400E6540` has a single mirror compare (`0x1400E6557` / branch
`0x1400E655E`), so one NOP covers both old anchors. The send helper is
`0x1400E6A40`, the `/visit` helper `0x1400E6C10`. These gates only bypass local
item/capability checks; the request is still sent to the server as
`teleport_request` and the target still accepts with `/tpaccept`. `/tpaccept`
itself has no mirror gate.

## `pose-motion` - always emit `pose_motion`

Version 0.1.0, 1 patch:

| patch | VA | original | replacement |
|---|---|---|---|
| `pose-motion-branch` | `0x1403B786D` | `75 0E` | `90 90` |

The pose builder `0x1403B7830` reads the latch `client+0xB94A` (set by the
`PBMOTN` v4 pong handler) and otherwise skips the motion packer `0x1403B74D0`,
emitting bare `pose` (variant `0x4C`). NOPing the branch always packs the
motion u64, whose bits 16..23 carry the signed head pitch, and emits
`pose_motion` (variant `0x4D`). It uses no cave bytes and is harmless when the
latch is already set.

## `chat-channels` - channel-aware chat send

Version 0.1.0, 1 patch:

| patch | VA | original | replacement |
|---|---|---|---|
| `channel-chat-send-branch` | `0x140047CFD` | `0F 84 D2 02 00 00` | `90 90 90 90 90 90` |

The branch tests the per-process latch `client+0xB982`, which is set by the
`PBCHST` v4 pong handler (`0x1403417E5`). When clear, the client builds untagged
`chat` (message tag `0x37`); NOPing the branch forces the channel-aware path
(tag `0x39`) so the selected Global/World/Friends flags are sent. The 1602
client itself sends `PBCHST\0\x03`; a server replying `nonce + 1` sets the
latch, so this patch is redundant with the local server (kept as a fallback).
The local server routes global to everyone, world to the same realm and
friends-only to accepted friends. No cave bytes.

## `chat-notice` - colored local server notices and snowman marker

Version 0.2.8, 8 patches. The 106-byte stub is in `.reloc` padding at
`0x142B8E794` (`0x6C` = 108 bytes available). A 102-byte helper lives in the
`.rdata` zero run at `0x14262E440`, the 60-byte right-click nop stub at
`0x14262E4A6`, the 202-byte snowman handler at `0x14262E500`, and the
35-byte snowman immune stub at `0x14262E5D0`. The right-click nop is part of
the default roster; `PEBBLE_CHAT_NOTICE_RIGHTCLICK=0` leaves it out (91
patches). The same hook prints
the private server's command replies (`.hub`, `.home`, `.seed`, `/tp`,
WorldEdit, ...): they arrive as `01 02` + color + text error strings and print
as head-less local command lines.

| patch | location | original | replacement |
|---|---|---|---|
| `map-reloc-padding` | file offset `0x2F8` | `94 87 01 00` (`0x18794`) | `00 88 01 00` (`0x18800`) |
| `reloc-executable` | file offset `0x314` | `40 00 00 42` | `40 00 00 62` (`\|= 0x20000000`) |
| `stub` | file offset `0x2B87F94` (VA `0x142B8E794`) | 106 zero bytes | 106-byte stub |
| `helper` | `0x14262E440` | 102 zero bytes | 102-byte helper |
| `rightclick-stub` | `0x14262E4A6` | 60 zero bytes | 60-byte snowman right-click nop stub |
| `snowman-handler` | `0x14262E500` | 202 zero bytes | 202-byte snowman handler |
| `immune-stub` | `0x14262E5D0` | 35 zero bytes | 35-byte snowman immune stub |
| `snowman-immune` | `0x14031B44E` | `E8 FD 0E 86 00` | `E9 7D 31 31 02` |
| `snowman-rightclick-nop` | `0x14031C544` | `E8 37 79 86 00` | `E9 B7 22 87 02` |
| `hook` | `0x140341AA1` | `48 8B 84 24 C0 01 00 00` | `E9 EE CC 84 02 90 90 90` |

The hook is the Error-message arm of the server-message dispatcher (Error
discriminant `0x69`), with resume `0x140341AA9`. The Error string layout on the
dispatcher stack is capacity `[rsp+0x258]`, pointer `[rsp+0x260]`, length
`[rsp+0x268]`. The stub reads the length (at least 3) and the `01 02` marker at
the pointer, rewrites the marker to UTF-8 `§` (`C2 A7`), prints
`§<color><text>` through the chat printer `0x1402C37B0` (client from
`[rsp+0x70]`), deallocates the string with `0x141777B20`, and continues the
message loop at `0x14033E290`. Non-matching errors jump to the helper: it
handles the `01 03` snowman marker by calling the snowman handler only when
`client+0x8570 == 1` (Hall), and the `01 04` killall marker by zeroing the local
mob Vec length at `client+0x420`; both consume the string and continue the loop.
Otherwise it replays the original instruction and resumes at `0x140341AA9`.
The `0x14033E290` continuation (not `0x14033E27D`) matters because the latter
re-polls the message queue mid-iteration and corrupts it. The arm is only
reached on the `[client+0x8028]==0` dispatch path. 1602 has no snowman mob
kind: the handler calls the 1602 NPC actor constructor `0x140B85350(&client+
0x130F8, 2, &pos, 0.0)` to append a `0x2F0`-byte actor to the snowmen/NPC
actor vector at `client+0x130F8` (cap/ptr/len `+0x130F8/+0x13100/+0x13108`).
Argument `2` uses the constructor's randomised snowman appearance path (varied
models); the handler then sets actor kind `+0x2E2=0` (snowman model and snowman
sounds) and walk flag `+0x2DC=1` (wandering snowman-villager AI), and
initialises the live flag `+0x190=1`, position `+0x194`, yaw `+0x1A0=0` and
home position `+0x218`. No `0x90`-byte Snowman Shopkeeper record is created in
the separate snowfolk vector at `client+0x10A58`, so the snowman wanders in
the Hall instead of standing as a shopkeeper. The position is the player's
feet position at `client+0x14550` plus 3 blocks east and south. The
`snowman-immune` hook replaces the actor-hit call at `0x14031B44E` (to
`0x140B7C350`) with a jump to the immune stub: when `rsi` (client) has
`client+0x8570 == 1` and `rcx` (actor) has kind `+0x2E2 == 0`, it returns
`al=0` without calling the hit function, so Hall snowmen take no damage and
never set their dead flag `+0x2E7`; all other hits call the original function.
Because the hook is entered with a `jmp` (no return address pushed), both paths
end with `jmp 0x14031B453` (the instruction after the replaced call) instead
of `ret`. Live-verified: attacking the Hall snowman 20 times leaves `+0x2ED=0`
and `+0x2E7=0` and does not crash the client.
**Enabled by default** (`PEBBLE_CHAT_NOTICE_RIGHTCLICK=0` leaves it out):
the `snowman-rightclick-nop` hook replaces the right-click actor speech call at
`0x14031C544` (`call 0x140B83E80`) with a jump to the 60-byte right-click stub
at `0x14262E4A6`. The stub first validates the inputs: a null vector header
`rcx` (`&client+0x130F8`), a null data pointer `[rcx+8]` or an out-of-range
index `rdx >= [rcx+0x10]` all take the skip path (`xor eax,eax`, resume) so it
never dereferences an uninitialised actor vector. For a valid actor of kind
`+0x2E2 == 0` (snowman) it also skips the speech call; `rcx`, `rdx` and `r8`
are left untouched for the call path. It returns to `0x14031C549` (after the
replaced call), leaving the output event Vec empty, so right-clicking the Hall
snowman does nothing (no speech, sound or dialogue). All other actor kinds
call the original speech function and then resume at `0x14031C549`.
The stub originally sat at `0x14262E5F3`, but bytes written into that part of
the `.rdata` zero run are read during startup: a client with them applied
panicked at `src/loadbar.rs:246:33` (`RefCell already mutably borrowed`) a few
milliseconds after graphics init, even though the hook itself never ran before
the menu (verified with an `int3` at the stub entry: it never fired, yet the
panic happened). The panic is deterministic, not a race: 9/9 launches with the
old patches crashed while 6/6 launches without them reached the menu, and the
39 stub bytes alone (no hook) reproduced it. Moving the stub to
`0x14262E4A6` (next to the helper) removed it: 6/6 launches with the feature
enabled reach the menu.

## `styled-chat-format` - colored `Name >> Text` styled chat

Version 0.1.1, 4 patches. The 544-byte stub lives in the `.rdata` zero run at
`0x14262DF00`; the mod marks `.rdata` executable and combines with
`summon-1602` and `chat-notice`.

| patch | location | original | replacement |
|---|---|---|---|
| `stub` | `0x14262DF00` | 544 zero bytes | 544-byte stub |
| `hook` | `0x14031E4A6` | `49 8D 54 24 01` | `E9 55 FA 30 02` |
| `color-parse` | `0x140B90578` | `0F 84 B2 00 00 00` | 6 x `90` |
| `rdata-executable` | `.rdata` header + `0x24` | section characteristics | `\|= 0x20000000` |

The hook runs right after the styled-chat entry copy in the 1602 handler at
`0x14031E290` (resume `0x14031E4AB`). The stub finds the chat Vec at
`client+0x13848/+0x13850/+0x13858`, allocates new from-name and text strings
with `0x141777B10`, rewrites the entry to
`§eName §8>> §fText` for both own (`style: "gold"`, `entry+0x39 == 1`) and
other players (`style: "plain"`, `entry+0x39 == 0`), and to
`Name §8>> §fText` (plain from-name) for `style: "pebble"`
(`entry+0x39 == 2`), sets `entry+0x38 = 1`, and frees the old strings with
`0x141777B20`. The pebble style draws the from-name with a per-character
gradient that does not parse section-sign codes; prefixing it with `§e` would
render the literal `e` (previously `7`) in the gradient. The entry's look at
`+0x30/+0x34` is left intact for the head portrait. The color gate at
`0x140B90578` in draw routine `0x140B900B0` is NOPed so section-sign colors
render in styled chat text and names.

## `online-list-style` - donator-orange own name in the Online list

Version 0.1.0, 5 patches. The 98-byte wrapper lives in the unused `.text`
padding at `0x1422A3F70` (0x90 bytes available) and the two colour globals
live in the `.data` padding at `0x14233B3B0` (0x50 bytes available).

| patch | location | original | replacement |
|---|---|---|---|
| `wrapper` | `0x1422A3F70` | 98 zero bytes | 98-byte wrapper |
| `call-hook` | `0x1400AE255` | `E8 E6 40 74 00` | `E8 16 5D 1F 02` |
| `main-color` | `0x1407F27D4` | `41 8D 9F FF FF FF 00` | `8B 1D D6 8B B4 01 90` |
| `shadow-color` | `0x1407F2849` | `41 81 CF 3F 3F 3F 00` | `44 8B 3D 64 8B B4 01` |
| `color-globals` | `0x14233B3B0` | 8 zero bytes | `FF FF FF FF 3F 3F 3F FF` |

The Online list row loop calls the shared name-style routine `0x1407F2340`
at `0x1400AE255` with the player's `name_styles` byte: `0=plain`, `1=gold`
(remote players, default yellow `#FFBF26`), `2=pebble` (the viewer's own name,
cyan/purple gradient). The wrapper checks the style argument on the caller
stack: for style `2` it redraws through the plain path (`style 0`) with the
plain-path main/shadow colours redirected to the two globals, setting them to
donator orange `#FF8C00` (`0xFF008CFF`, BGRA) and shadow `#3F2300`
(`0xFF00233F`) for the call, then restoring the white/gray defaults
(`0xFFFFFFFF`/`0xFF3F3F3F`). Styles `0` and `1` tail-jump to `0x1407F2340`
unchanged, so remote names stay yellow and chat/overhead styles are untouched.

## `summon-1602` - client-side `/summon <mob|critter>`

Version 0.2.0, 3 patches. The 461-byte stub is in `.rdata` at
`0x14262E120` and the 373-byte name table at `0x14266A3C0`; `.rdata` is
made executable by `styled-chat-format`.

| patch | location | original | replacement |
|---|---|---|---|
| `stub` | `0x14262E120` | 461 zero bytes | 461-byte stub |
| `name-table` | `0x14266A3C0` | 373 zero bytes | 27 mob + 8 critter name entries |
| `hook` | `0x14003FB7C` | `4C 89 F9 48 89 FA` | `E9 9F E5 5E 02 90` |

The hook intercepts the connected chat path after the `.tp`, `.god` and
`.speed` hooks. It accepts `.s <mob>` (also what `slash-prefix` turns
`/summon <mob>` into) for the 27 known 1602 mob kinds 0..26 or a decimal kind,
spawns the mob 1.5 units east/south through `0x140CD6670` (container
`client+0x400`, registry `client+0x29c0`, position from
`client+0x14550`), and sends the `SUMMON_SYNC` ping nonce `0x53594E43`
through `0x1406BF720` so the server promotes this client to mob authority.
Critter names (pig 3, skeleton/red_skeleton 4, goblin 5, mage/goblin_mage 6,
horse 7, deer 8) are table entries with kind | 0x80 and spawn locally through
the 0x3b8-byte critter collection spawner `0x140C9DED0` (manager
`client+0x778`). Anything else (notably `.s item ...`) resumes the original
path (`0x14003FB82`).

## `summon-unlocker` - obsolete 1207 mod

The 1207 `summon-unlocker` (`summon_unlock_1207.py`, still pinned to the 1207
hash) is not in `default_mods`; it was replaced by `summon-1602`.

## Archived: `full-illumination` - Hall-only terrain illumination

Archived and disabled by default: no longer in `build_pbmod.default_mods`; use
`--archived` (or `build_pbmod --archived`) to opt in.

Version 0.1.0, 1 patch: a 161-byte in-place WGSL text replacement at
`0x1425F6FAB` in `.rdata`. The replacement has exactly the same length, so no
section header or offset changes.

Original:

```wgsl
fn curve(l: vec3<f32>) -> vec3<f32> {
    let x = 1.0 - clamp(l, vec3<f32>(0.0), vec3<f32>(15.0)) / 15.0;
    return (1.0 - x) / (x * 3.0 + 1.0) * 0.95 + 0.05;
}
```

Replacement (same length, padded with spaces before the closing brace):

```wgsl
fn curve(l:vec3<f32>)->vec3<f32>{
if(g.extra.y < -0.5 && g.fog.z > 5.0){return vec3<f32>(1.0);}
return l/(60.0-3.0*l)*0.95+0.05;
                               }
```

The Hall's void sky (`g.extra.y = -1`) and sky-light subtraction
(`g.fog.z = 11`) select full brightness; Home and normal dimensions keep the
original curve. Face shading and corner AO are untouched. No code is executed
and no section header changes, so it combines with every other mod.

## Cave allocation

`cave = VA + VirtualSize`, `spare = SizeOfRawData - VirtualSize`. Every spare
region used below is zero-filled. File-backed caves:

| region | cave VA | spare | user | stub size | left |
|---|---|---|---:|---:|---:|
| PE headers | `0x140000318` | `0xE8` (232) | `v-trigger` | 102 | `0x82` |
| `.text` | `0x1422A3F70` | `0x90` (144) | `online-list-style` | 98 | `0x2E` |
| `.data` | `0x14233B3B0` | `0x50` (80) | `online-list-style` globals | 8 | `0x48` |
| `.xdata` | `0x142B5E640` | `0x1C0` (448) | `slash-prefix` main | 411 | `0x25` |
| `.idata` | `0x142B6525C` | `0x1A4` (420) | `slash-prefix` spawn + gold | 253 + 100 | `0x43` |
| `.tls` | `0x142B66010` | `0x1F0` (496) | `speed-command` | 417 | `0x4F` |
| `.rsrc` | `0x142B75580` | `0x80` (128) | `slash-prefix` WorldEdit | 127 | `0x01` |
| `.reloc` | `0x142B8E794` | `0x6C` (108) | `chat-notice` | 106 | `0x02` |
| `.rdata` zero run | `0x14262DF00` | `0x720` (1824) | `styled-chat-format` / `summon-1602` / `chat-notice` | 544 + 432 + 304 + 102 + 60 + 202 + 35 | `0x91` |

Mapped zero tail of `.reloc` (RVA `0x2B8E800`..`0x2B8F000`, `0x800` bytes,
memory-only):

| user | VA | size | end |
|---|---|---:|---:|
| `tp-command` | `0x142B8E800` | 252 | `0x142B8E8FC` |
| `god-mode` | `0x142B8E910` | 412 | `0x142B8EAAC` |
| `slash-prefix` clear stub | `0x142B8EB00` | 152 | `0x142B8EB98` |
| `slash-prefix` `//replace` router | `0x142B8EB98` | 75 | `0x142B8EBE3` |
| `slash-prefix` helper | `0x142B8EC60` | 928 (`0x3A0`) | `0x142B8F000` |

`0xE5` bytes remain in the gaps. The file ends at RVA `0x2B8E800`; the
following `0x800` bytes up to `SizeOfImage` `0x2B8F000` are the mapped zero
tail. They are not file-backed, so they are used only in memory mode, where
`memory_patch.py` makes the suspended process's pages RWX. For `--copy`,
`pbmod.make_copy_loadable` extends the last section (`.reloc`) header:
VirtualSize and SizeOfRawData grow (raw rounded to `FileAlignment`) and the
characteristics get `0x20000000 | 0x80000000` (execute + write), so the tail
becomes file-backed and writable. The slash-prefix helper keeps mutable Hall
spawn and pending-snap data there, which is why the writable bit matters.

Section headers extended by the patchers themselves:

| mod | section | edits |
|---|---|---|
| `speed-command` | `.tls` | VirtualSize -> SizeOfRawData; Characteristics `\|= 0x20000000` |
| `slash-prefix` | `.xdata`, `.idata`, `.rsrc` | same |
| `chat-notice` | `.reloc` | same |
| `styled-chat-format` | `.rdata` | Characteristics `\|= 0x20000000` |

`v-trigger` uses header slack and `tp-command`/`god-mode` use the mapped tail,
so they patch no section header. `pbmod.apply_mods` rejects overlapping
patches, so no two mods patch the same header field; in the `--copy` path
`make_copy_loadable` runs after `apply_mods`.

