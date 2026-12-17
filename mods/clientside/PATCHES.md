# Clientside patch details

Technical notes, patch addresses and behavior for the built-in clientside mods.
See [`README.md`](README.md) for the overview, [`LAUNCHING.md`](LAUNCHING.md)
for launch commands, [`PACKAGES.md`](PACKAGES.md) for optional `.pbmod`
packaging, and [`REHARVEST.md`](REHARVEST.md) after a client update.

The names below are the built-in Python mods (`build_pbmod.default_mods`);
`.pbmod` files are only an optional export format.

## `unlock_1207.py` - local command gates, build 2026121207

```powershell
python mods/clientside/unlock_1207.py --list
python mods/clientside/unlock_1207.py $source1207 $newOutput        # build
python mods/clientside/unlock_1207.py $source1207 --dry-run         # verify only
```

The source must hash to
`8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610` (the
installed 2026121207 build), the output path must not already exist, and every
original byte is asserted before it is replaced. A different build is refused
rather than patched at the wrong offsets.

### What "That command is unavailable in this session." actually is

It is **not** a permission message. In 1207 it has exactly one emitter,
`0x140069a01`, and inside the command dispatcher `sub_1400685e0` exactly ten
jumps reach it. Every one of them is a *name-match failure*:

| site | meaning |
|---|---|
| `0x1400693fb` | empty command token |
| `0x140069447` | length outside 2..12 |
| `0x14006946d` | unmatched 2-character token |
| `0x14006952d` | unmatched 4-character token (`/top`, `/msg`, `/tpa`) |
| `0x14006957b`, `0x1400695e7` | unmatched 3-character token |
| `0x140069625` | unmatched 8-character token |
| `0x14006985d` | unmatched 9-character token (`/tpaccept`) |
| `0x14006a086` | unmatched 6-character token |
| `0x14006a093` | `/visit` **without** the mirror byte `client+0x3bc0` |

So an unknown or misspelled command prints it, and only `/visit` reaches it
through an actual capability check. Redirecting the emitter into a working
handler (for example `/give`'s arm at `0x14006bdb4` -> `0x14007b240`) would run
`/give` for *every* unrecognised command, with whatever registers that command
left behind. That is not a permission bypass; it is a mis-dispatch, and it is
not part of this repository.

`/give` itself is **ungated**: the dispatcher reaches it through the local chain
(`cmp dword ptr [r14], 0x65766967` / `je 0x14006bdb4`) and
`sub_14007b240` reads no gamemode, operator, owner, mirror or realm byte.
Nothing has to be patched for `/give <item> [count]` to work; if it fails, the
message comes from a different path.

### The gates that do block local commands

| patch | address | original | effect |
|---|---|---|---|
| operator command block, creative byte | `0x140068ba4` | `75 47` | `/tp`, `/op`, `/deop`, `/kick`, `/ban`, `/unban` are parsed locally instead of skipped |
| operator command block, operator byte | `0x140068bad` | `74 3e` | same, for `client+0x5eca` |
| `/day`, `/night` | `0x140068e86` | `74 33` -> `eb 33` | no longer require `client+0x5ec8 == 1` |
| `/time`, `/weather` | `0x140068eb9` | `74 34` | no longer require `client+0x5ec8 != 0` |
| `/time`, `/weather` | `0x140068ec7` | `75 26` | no longer require `client+0x3878 == 1` |
| `/visit` | `0x14006a093` | `0f 84 68 f9 ff ff` | no longer require the mirror byte `client+0x3bc0` |
| local chain inside a test realm | `0x140068f50` | `0f 84 e4 04 00 00` -> `e9 e5 04 00 00 90` | always run the local command chain instead of the test-realm branch that only forwards server command names |

The creative-inventory path `sub_1402f3010` (middle-click stack requests, not
`/give`) has its own 14 local-state gates at `0x1402f306d` .. `0x1402f3125`
that print `Live creative inventory is unavailable right now.`, plus a
206-entry relative item table at `0x141f2f214`.

Rewriting that table is **not** enough on its own: the range check immediately
before it refuses any id outside 1..206 without ever reading the table.

```
0x1402f312b  movzx eax, bp
0x1402f312e  dec   eax
0x1402f3130  cmp   eax, 0xcd
0x1402f3135  ja    0x1402f330e   ; "This item can't be created in a live world."
...
0x1402f3149  jmp   rax           ; relative item table
```

So the patcher replaces that whole 32-byte lookup with `jmp 0x1402f314b`, the
give arm, and every gate branch is NOPed. The distance check is gone by
construction, not merely widened.

### What this does not do

- It does not grant server permissions. `/tp`, `/op`, `/kick` and the rest still
  send the same request to the server, which still decides.
- It does not make `/test` available. That handler is gated on the owner byte
  `client+0x3790`, whose only writer is the internal `PBTEST.4` event
  (`0x1402acc49`). Forcing that byte would enter the client-local realm-switch
  machinery, which has not been verified as recoverable; it is deliberately
  out of scope here.
- It does not stop the client from uploading its progress, including inventory
  changed by local `/give`, on a live server. Treat a live server as
  authoritative and use a disposable account and save root.

### Risks

- Forcing the creative-inventory gates means the give arm can run without the
  preconditions it normally expects (open containers, realm state, pending
  saves). An inventory or save inconsistency, or a crash, is possible.
- The `/visit` requirement exists so a join cannot be requested without the
  mirror item; the server still validates the join.
- Keep a copied save root. Do not point this at an account, world or inventory
  you care about.


## `test-realm` (opt-in, unverified)

Skips the `/test` owner gate so the handler runs its local scenario instead of
printing `The private test realm is only available to the server owner.`:

```
0x14014c86c  cmp byte [rcx + 0x3790], 0
0x14014c873  je  0x14014c88b        ; message arm -> NOPed
```

`client+0x3790` is only ever written by the internal `PBTEST.4` event, which a
stock session never sees. This mod is **separate** because the realm switch
it unlocks saves, swaps and restores realm state locally, and its return path
has never been exercised in a real client. It is included in the built-in
default set; use it only with a throwaway profile (to run a custom subset, pass
`--mod FILE.pbmod` or omit it from your own build).

### `/help` cannot be extended from the server

`/help` is built and printed entirely in the client (`0x14007d9c0`), from the
78-pair table at `0x141f394b0`. Nothing is sent to the server, so no emulator or
proxy change can add a line to it. Options, in order of effort:

1. an emulator notice on join or on a new command that lists the admin commands
   (works today, but it is not `/help`);
2. a clientside patch to that table, which needs the printer's entry count and
   spare space for new `&str` pairs — not done yet.




The table at `0x141f2f214` holds 206 signed 32-bit relative offsets, indexed by
`item_id - 1`, so the valid ids are 1..206 (the check is `cmp eax, 0xcd`
= 205). Exactly 26 entries reach the give arm `0x1402f314b`; the other 180
reach the refusal at `0x1402f330e`.

Allowed by the stock client:

```
1  2  3  4  5  6  7  8  10
35 36 41 42 45 50 55 56 57
89 91 96 105 106 107 108 206
```

Refused by the stock client (180 ids):

```
9  11-34  37-40  43-44  46-49  51-54  58-88
90 92-95  97-104  109-205
```

That split is byte-verified against the installed build. Display names for
these ids are **not** recoverable from the file: the catalogue is built at run
time by `sub_1410ace70`, which indexes a heap array of `0x38`-byte records
(`base + id*0x38` for `id < 0x100`, a second array for `id >= 0x100`), and
neither base nor count exists in the image. `docs/ITEMS.md` covers records from
id 256 upward; every whitelist id is below 256, which is exactly the part the
static analysis could not reconstruct. Naming them from the material tables
would conflate two numbering spaces, so only the ids are recorded here.

This list is historical once the mod is installed: the lookup is replaced by an
unconditional jump to the give arm, so the 180 refusals no longer happen and
the whitelist cannot limit anything. It is kept because it documents what the
stock build allowed, and therefore which ids were previously unreachable.

### Verified so far

- `_re/test_clientside_unlock_1207.py` checks the build guard, the refusal of a
  wrong hash, the output-never-overwritten rule, and that each patch is applied
  at its documented offset with exactly the documented bytes.
- Confirmed in a running 1207 client: creative-menu items that previously
  printed `This item can't be created in a live world.` are now creatable.
- Not yet verified: launching the patched client, and what each newly reachable
  command does in a real session. Only a running client can settle that.

### Two things that look like detection but are not

- The title screen shows `PEBBLE_SERVER_NAME` verbatim (resolver `0x1411a97ee`),
  defaulting to `assets/shared-server.json` -> `"Pebble Official"`. Local
  emulator launches use `"Pebble custom"`; the title is a label you supplied,
  not a singleplayer mode switch.
- `/v` is not a client command. A stock client consumes it in the length-2 arm
  (`0x14006945d`) and prints the unknown-command fallback, so it never reaches
  the server. `mods/mitm/commands/v_bridge_1207.py` rewrites that token into a
  reserved ping nonce, but its hook at `0x14006880a` sits on a branch that
  two-character tokens do not take, so no trigger is emitted yet. The server
  side is implemented and verified: a ping with nonce `0x504256414E495348`
  toggles the private visibility mode and is never answered with a pong.
  Until the hook moves to the length-2 arm, use `/gamemode 2` and
  `/gamemode creative` on the emulator, which produce the same server state.

## `tp-command` - coordinate teleport without a client gate

Stock clients only accept `/tp home` or `/tp <player>` on the normal
dispatcher path (and that route is itself behind local session/state checks),
while the coordinate form `/tp <x> <y> <z>` lives in the operator-gated block.
Plain `.tp x y z` chat never reaches it at all. This mod hooks the chat
submit path at `0x140038e17` (before the client branches between plain chat and
the slash dispatcher) and, when the trimmed text starts with `.tp ` or `/tp `,
splits the next three arguments into slices and calls the client's existing
coordinate-teleport routine `0x140077e20` directly. That routine accepts `~`
and `^` relative coordinates, clamps to the world extent and writes the player
position; the client then streams its new pose upstream as normal movement.

| patch | address | effect |
|---|---|---|
| map-stub-padding | `.text` SizeOfRawData | map the 265-byte stub written in the section padding |
| stub | `0x141e802f0` (padding) | prefix check, 3-token splitter, call `0x140077e20` |
| chat-submit hook | `0x140038e17` | replaces the `/` first-char branch (`83 b8 c8 39 00 00 ff 0f 84 6d 29 00 00`) |

`v-trigger` uses the separate `.reloc` padding (stub at `0x142705f98`)
so it can be combined with `tp-command` and `slash-prefix` in one patched
client. The launcher's
built-in Python mod set applies every shipped mod together;
`mods\launch.cmd --dry-run` verifies the complete set.

Every other message follows the original branch (`/` to the slash dispatcher,
anything else to plain chat including invalid `.tp` forms), so the proxy still
answers malformed `.tp` with its usage line. The hook bypasses the client-side
operator/state gate; it grants no server permission, but client position is
authoritative and the server receives the resulting `pose_motion`. Requires the
exact 2026121207 build (`8ade0046...5610`).

## `summon-unlocker` - `/summon` in connected sessions

In a connected realm the length-7 command arm at `0x140069553` only matches
`/friend` and `/unmute`; `/summon` falls through to
`That command is unavailable in this session.` The alternate local parser
already contains the `/summon item <item> [count] [x y z]` handler
`0x1400651d0` (same dispatcher arm as `/spawn`), so this mod redirects the
unmatched length-7 path to that handler when the token is `/summon`, passing
the parsed argument slices (`rdx = &tokens[1]`, `r8 = token_count - 1`) and
returning through the normal command epilogue `0x14006c761`.

| patch | address | effect |
|---|---|---|
| map-rdata-padding | `.rdata` SizeOfRawData | map the stubs written in the rdata padding |
| rdata-executable | `.rdata` characteristics | allow execution from the padding |
| stub | `0x1424bd610` (padding) | `/summon` check, call `0x1400651d0`, jump to epilogue |
| dot-stub | `0x1424bd650` (padding) | `.s <mob> ...` tokenizer + 35-name case-insensitive lookup, call `0x1400651d0`, jump to chat epilogue |
| hook | `0x14006957b` | replaces `jne 0x140069a01` (`0f 85 80 04 00 00`) |
| dot-hook | `0x140038e32` | connected plain-chat path: routes `.s <mob>` locally, otherwise replicates `mov rcx,rbx; mov rdx,rdi; call 0x140deefd0` |

It uses the `.rdata` padding rather than the `.text` padding, so it combines
with `tp-command` (which uses `.text` at `0x140038e17`, ending before our
dot-hook at `0x140038e32`). `.s <mob> [args]` is consumed client-side and calls
the same local summon handler as `/summon`, so mobs spawn only on this client
and nothing is sent to the server/proxy. The first argument is matched against
the client's 35-name summon table (`item` excluded, so `.s item ...` and numeric
item specs still reach the proxy's item path; `jelly`/`fire_jelly`/`water_jelly`
are treated as mobs, use `.s item jelly` for the item). Other commands,
including `/friend` and `/unmute`, keep their original paths. Requires the exact
2026121207 build (`8ade0046...5610`).

## `god-mode` - `.godmode` damage immunity (`.god` alias) and `.heal`

Plain `.godmode` (or `/godmode`) is the main local toggle; `.god` and `/god` are
accepted aliases. The chat hook at `0x140038e24` (immediately before the `/`
dispatcher and `summon-unlocker`'s dot hook) toggles a byte in the `.data`
section padding, prints `God mode enabled.` / `God mode disabled.` through the
local chat printer, and consumes the line so the proxy and server never see it.
`.heal` (or `/heal`) is also consumed there: it calls the max-health routine
`0x1400c61d0`, writes the result to `client+0xe67c`, and prints `Healed.`,
matching the local `/heal` handler while bypassing the dispatcher's session
gates. The damage function `0x1401fe480` is hooked at its entry: while god mode
is enabled it returns immediately before the prologue (no health loss,
knockback, hurt cooldown or death); while disabled it replays the three
overwritten pushes and resumes at `0x1401fe486`.

The flag lives in `.data` padding; the section's virtual size is raised to its
raw size and it is marked executable. This is independent of the `.text` and
`.rdata` caves used by `tp-command` and `summon-unlocker`, so all four mods
can be combined.

## `speed-command` - `.speed 1-5` speed stat and automatic Hall speed

`.speed <1-5>` (or `/speed <1-5>`) sets a local speed-stat multiplier from
1x to 5x. The chat hook at `0x140038e29` (after the `.godmode`/`.god`/`.heal` hook and
before the `/` dispatcher) parses the level, checks the admin operator flag at
`client+0x5ec8` (non-admins fall through to the local server's
`Speed is admin-only.` reply), updates the factor in the `.tls` section
padding, prints `Speed set.`, and consumes the line. The stat hook at
`0x14022c999` multiplies the per-tick speed stat store (`client+0xe6c4`, the
same stat Boots of Swiftness raises by `+0.25` to 125%) by that factor, so the
Equipment screen percentage and actual walking scale together and the
recompute cannot overwrite the value. Invalid values keep the normal chat path.
The stat hook also watches the current-realm discriminant at `client+0x3bc8`
(1 = Hall): entering the Hall sets 2x for everyone, leaving the Hall restores
1x, and an admin's manual value persists until the next realm change. The
multiplier resets to 1x when the client restarts.

## `tpa-unlocker` - Magic Mirror gates for `/tpa`, `/visit`, `/home`

The 1207 client tracks the server's Magic Mirror capability in
`client+0x3bc0` (and the home mirror state in `client+0x3bc8`). A server that
does not send the internal `PBFRTV` capability event - including the official
server and the local emulator - leaves those bytes zero, so `/tpa` answers
`Teleport requests need a Magic Mirror on this server.`, `/visit` fails its
helper re-check, and `/home` can refuse. The `creative-unlocker` mod already
NOPs the `/visit` dispatcher gate at `0x14006a093`; this mod patches the
remaining mirror gates without overlapping it:

| patch | address | original | effect |
|---|---|---|---|
| `/tpa` handler gate | `0x1400df830` | `75 18` -> `eb 18` | skip the mirror/item check in `sub_1400df810` |
| `/tpa` send-helper gate | `0x1400dff12` | `75 18` -> `eb 18` | skip the mirror/item check in `sub_1400dfee0` |
| `/tpa` offline-branch gate | `0x1400df959` | `0f 84 ...` -> NOP6 | always search the friends/offline branch |
| `/visit` helper re-check | `0x1400e00bd` | `80 b9 ... 01 75 22` -> NOP9 | helper `sub_1400e00b0` no longer returns false without `+0x3bc0` |
| `/home` mirror gate | `0x140069d68` | `74 1d` -> `eb 1d` | skip the `+0x3bc8`/item check in `/home` |
| friends-panel flag | `0x1402c545d` | `movzx ebp, byte [rax+0x3bc0]` -> `mov ebp, 1` | panel sees the capability |
| friends-panel gate | `0x1402c83e8` | compare `+0x3bc0` with `0xff` | always take the mirror-enabled branch |

`/tpaccept` itself has no mirror gate. The local emulator also injects Magic
Mirror item 500 into login progress by default (`PEBBLE_GUEST_MIRROR=0`
disables it), but the clientside mod is what lets a probe/stock client use
the capability branch (and works even with a full inventory or without the
item).

The local emulator (and `_re/start_local.ps1`) also injects Magic Mirror item
500 into login progress by default (`PEBBLE_GUEST_MIRROR=0` disables it), so a
stock client can use the item fallback. `welcome.mirror:true` does not set
`client+0x3bc0`. Keep this mod for the capability branch, the friends list,
a full inventory, or a server without login-progress injection.

It grants nothing by itself: the request still goes to the server as
`teleport_request`, and the target still has to accept with `/tpaccept`. The
emulator answers both, including the realm switch when the two players are in
different realms.

## `slash-prefix` - `/` as the custom-command prefix

Hooks the connected chat-submit path at `0x140038e0f` (replacing the
`mov rdi, [rsp+0xf8]` instruction just before `tp-command`'s hook) and rewrites
input before the existing dot-command hooks run:

| input | result |
|---|---|
| `/foo ...` | first byte rewritten to `.`, then continues through `.tp`/`.godmode`/`.god`/`.heal`/`.speed`/`.s` and the proxy dot commands (for example `/d <item>` → `.d`, `/drop <item>` → `.drop`) |
| `//foo ...` | one leading `/` stripped in place, so the stock slash dispatcher receives the vanilla `/foo ...` command |
| `//pos1`, `//pos2`, `//set <block>` | rewritten to `.pos1`, `.pos2`, `.set <block>` so the local server's WorldEdit dot commands run (a small `.rsrc` padding stub does the rewrite; other `//` commands stay vanilla) |
| `/c` | always local creative (calls the client mode-apply routine `0x140268ce0` with creative, and clears the spectator flag `client+0x5ec9`) |
| `/s` | local survival (same routine, survival flag) |
| `/s <mob ...>` | falls through the generic rewrite to `.s <mob ...>`, so the existing summon hook still spawns the mob |
| `/fly` | left as `/fly` so the stock client `/fly` handler runs (creative gate, `client+0xe6e1` toggle, `Flying.`/`Landed.` notices) |
| `/clearchat` | left as `/clearchat` so the stock client chat-clear handler runs |
| `/cc`, `/cls` | exact aliases that call the stock slash dispatcher with `/clearchat` directly (no buffer rewrite/free issues) |
| `/gold <n>` | parses a decimal amount, writes it to the client coins field `client+0x70c0`, and prints `Gold set.` |
| `/summon ...` | rewritten to `.s ...` so the local summon handler stays reachable through the existing `.s` hook |
| `/spawn` | applies the same position/state reset as the client coordinate teleport (`0x140077e20`) and prints `Respawned.`. In the Hall (`client+0x3bc8 == 1`) it uses the configured Hall spawn point; elsewhere it uses the client's stored spawn point at `client+0xeadc` |
| `/setspawn`, `/spawnpoint` | copies the current position to `client+0xeadc` and the configured Hall spawn point, then continues as `.setspawn` / `.spawnpoint` so the local server persists it and prints the confirmation |
| `/hub` | copies the configured Hall spawn point to the client spawn point and position, then rewrites to `.hub`; the proxy maps `.hub` to the normal Hall `join` (the local server also handles `.hub` directly), so `/hub` enters the Hall at the Hall spawn |
| `/home` | generic rewrite to `.home`; the proxy maps `.home` to `.go home` (a normal `join` of your own Home realm) |
| `/join` | generic rewrite to `.join`; the proxy treats `.join` as an alias for `.go`/`.goto` |
| `/time`, `/day`, `/day-on`, `/day-off`, `/night` | generic rewrite to `.time`, `.day`, `.day-on`, `.day-off`, `.night`; the proxy applies them as local client clock commands. Day lock is on by default; `/day-off` disables it and `/day-on` (or `/day`) re-enables it |
| `/tpa`, `/tpaccept`, `/tpdeny` | generic rewrite to `.tpa`, `.tpaccept`, `.tpdeny`; the proxy translates them to the stock `teleport_request` / `teleport_accept` messages (deny is local because the official protocol has no deny message) |
| other text | unchanged |

The `/s` conflict is resolved by argument: bare `/s` is survival; `/s <mob>`
is summoning. Plain `.s <mob>`, `/summon <mob>` and `//summon <mob>` also keep
working (the latter through `summon-unlocker`'s dispatcher hook). Plain `.c`
still toggles through the proxy, while `/c` is deterministic creative.

The main stub lives in the unused `.xdata` padding at `0x1426d8e64`; the
`/spawn`, `/gold`, and `/cc`/`/cls` helpers live in the unused `.idata` padding
at `0x1426df25c`, `0x1426df340`, and `0x1426df3a6`. The `/setspawn` /
`/spawnpoint` / `/hub` dispatcher, the realm-aware `/spawn` wrapper, the
per-tick pending `/hub` teleport, and the mutable Hall spawn coordinates live
in the unused `.pdata` padding at `0x142544a48` (spawn data at `0x142544bec`,
pending countdown at `0x142544bf8`). The per-tick hook replaces
`mov rcx, [rsi+0xe2c0]` at `0x14022c9a1` (right after `speed-command`'s stat
hook) and, once a `/hub` join has settled in the Hall, writes the Hall spawn
position/previous-position and zero velocity before resuming at `0x14022c9a8`.
Section virtual sizes are raised to their raw sizes; code sections are marked
executable and `.pdata` is also marked writable so `/setspawn` can update the
Hall spawn point. The Hall spawn default is loaded from
`_re/state/hall/spawn.json` when available (built-in default
`70.7053, 65.0, 64.4698`). The hook only uses the `.xdata`/`.idata`/`.rsrc`/
`.pdata` padding and the instructions at `0x140038e0f` / `0x14022c9a1`, so it
combines with every other shipped mod (`v-trigger` moved to `.reloc`).

## `chat-channels` - channel-aware chat sending

The client checks a per-process latch at `app+0x6215` before choosing between
untagged `chat` and channel-aware `channel_chat`; the latch is normally set by
the internal `PBCHST` v4 record whose wire producer is unknown. This mod NOPs
the branch at `0x14003fd76` (`je 0x140041902`, bytes `0f 84 86 1b 00 00` ->
`90 90 90 90 90 90`) so the client always takes the `channel_chat` path and
sends the selected Global/World/Friends flags. The local server then routes
global to everyone, world to the same realm, and friends-only to accepted
friends; `.global`, `.world`, `.friends` dot commands and `/global`, `/world`,
`/friends` slash forms are also supported.

## `full-illumination` - full terrain illumination

The Hall's dark dimension lighting ignores the normal `/time` clock. This
mod patches the embedded terrain WGSL text in `.rdata` at
`0x1421d47a0` (file offset `0x21d23a0`): the 161-byte `fn curve` function is
replaced in place (same length, spaces before the closing brace) with a
conditional curve that returns `vec3<f32>(1.0)` only when
`g.extra.y < -0.5 && g.fog.z > 5.0` (the Hall's void sky and sky-light
subtraction; observed Hall Globals: `extra.y=-1`, `fog.z=11`), and otherwise
uses the original formula (rewritten algebraically as
`l/(60.0-3.0*l)*0.95+0.05`). Home and normal dimensions therefore keep normal
lighting, while face shading and corner AO remain unchanged. No code is
executed and no section headers change; it combines with all other mods.

## `v-trigger` - experimental `/v` trigger

A stock 1207 client consumes `/v` in its length-2 slash arm before any server
sees it. The `v-trigger` mod packages the bridge that emits the reserved ping
nonce `0x504256414E495348` (which the proxy/emulator treat as a private vanish
toggle). It uses the `.reloc` padding (stub at `0x142705f98`), so it combines
with the other mods; the trigger path is still experimental/unverified in a
real client. See
[`docs/PROXY.md`](../../docs/PROXY.md) for the server-side `/v` behavior.

## `styled-chat-format` - colored `Name >> Text` styled chat

The native `styled_chat` handler (`0x1402689a0`) formats each entry as
`Name ? Text` and appends a 0xb8-byte chat entry. This mod hooks right
after the entry memcpy at `0x140268bb6` (`lea rdx, [r12+1]`, bytes
`49 8d 54 24 01`) and replaces it with a jump to a stub in unused `.rdata`
zero space at `0x14221b490` (made executable by `summon-unlocker`). The stub
finds the native separator, splits the sender name and message body, allocates
new strings, and rewrites:

- entry from-name String (`+0x18` cap, `+0x20` ptr, `+0x28` len) to
  `?eName` for the viewer's own line (`entry+0x39 == 1`) or `?7Name`
  for others;
- entry text String (`+0x00` cap, `+0x08` ptr, `+0x10` len) to
  `?eName?8>> ?eText` / `?7Name?8>> ?fText`
  (with no space between the name and `?8`, because the renderer adds one);
- `entry+0x38 = 1`, selecting the from-name-only prefix path and the
  space-separated message path in the chat renderer;
- the old text and from-name buffers are freed with the Rust deallocator.

A second patch NOPs the six-byte `je` at `0x14109bbf8`
(`0f 84 b2 00 00 00` -> `90` x6) in the text draw routine `0x14109b730`, which
forces section-sign color parsing for styled chat text and sender names. The
server sends `style: "gold"` for the viewer's own echo and `"plain"` for other
players as the self/other discriminator; the look field is left intact so the
client draws the real head portrait (or the globe fallback). Live-tested on
two clients.

## `chat-notice` - presence notices, snowman marker and local chat

The main stub lives in `.reloc` padding at `0x142705f98` (104 bytes available),
hooked into the `error` message arm at `0x1402a56c9` (original
`48 8b 84 24 f8 00 00 00`). Marker `0x01 0x02 <color> <text>` is rewritten in
place to UTF-8 `?<color><text>` and printed through the local chat
printer `0x14021c670`. The small helper in PE-header slack at `0x140000380`
handles marker `0x01 0x03` by calling the local summon handler `0x1400651d0`
with the single argument `snowman` (mob 33), but only when
`client+0x3bc8 == 1` (the actual Hall/hub). Outside the Hall the marker is
consumed without summoning.
