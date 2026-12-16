# Client-side command mods

These patch the game executable either in a **copy on disk** or, by default for
`--launch`, in the **suspended child process's memory**. Nothing is uploaded,
and no server permission is granted.

## Layout

```
mods/clientside/
  src/        patchers, launcher and automation (Python, the readable source)
  packages/   compiled .pbmod files, which is what the launcher loads
  README.md
```

Run the sources by module path, e.g. `python -m mods.clientside.src.launcher --list`,
or use `mods\pbmod.cmd` from the repo root, which fills that in.

## Re-harvesting offsets after a client update

Every patcher in this folder is pinned to build 2026121207 and image-base VAs.
After an update, re-derive all patch sites, section caves, client-field offsets
and documented string tables with:

```powershell
python _re/harvest_offsets.py --exe "$env:APPDATA\Pebble\updates\<build>\Pebble\Pebble.exe" `
    --json _re/harvested_<build>.json
```

The report marks every anchor `OK`, `CHANGED` or `ERROR`; see
[`docs/OFFSETS.md`](../../docs/OFFSETS.md) for how each offset was originally
derived, the mod-constant mapping, and the update checklist. Remember to update
`SOURCE_SHA256`, the section-cave constants, any field offsets embedded in stub
byte arrays, and `target_build` in `build_pbmod.py`, then rebuild the packages
into a fresh output directory. `python _re/harvest_offsets.py --verify-1207`
checks the current reference build.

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

## `pbmod` packages and the launcher

There is **no injection**: nothing is written into a running process, no DLL is
loaded, and the installed game is never modified. A mod is applied to a *copy*
of the executable on disk, and that copy is what gets started. That is how the
current test client was produced — a patched `stage3.exe` launched with its own
`PEBBLE_SAVES` root.

`unlock_1207.py` is the reference patcher. The same patches are also shipped as
a declarative package, `packages/creative-unlocker.pbmod`, which contains only
`mod.json`:

```json
{"format": "pbmod/1", "name": "creative-unlocker", "version": "1.3.0",
 "target_build": 2026121207, "target_sha256": "8ade...5610",
 "patches": [{"name": "creative-inventory-item-arm", "va": "0x1402f312b",
              "original": "0fb7c5ff...", "patch": "e91b00000090..."}]}
```

Because a package carries data and no code, loading one cannot execute
anything. The launcher enforces the rest:

```powershell
mods\pbmod.cmd                                        # list every patch
mods\pbmod.cmd --dry-run                              # verify, write nothing
mods\pbmod.cmd --launch --saves D:\tmp\saves `
    --server 127.0.0.1:28444 --server-name "Pebble custom" --web-url http://127.0.0.1:28081
mods\pbmod.cmd --launch --copy --saves D:\tmp\saves  # on-disk patched copy instead
```

The `.cmd` only wraps the module, so the long forms work too:

```powershell
python -m mods.clientside.src.build_pbmod                 # rebuild the package
python -m mods.clientside.src.launcher --list             # show every patch
python -m mods.clientside.src.launcher --dry-run          # verify, write nothing
```

Guarantees, each covered by `_re/test_pbmod.py`:

- a package targeting another build is refused before anything is written or
  launched;
- every patch must match its `original` bytes exactly, so a different build
  fails at the site instead of being patched at the wrong offset;
- two mods may not patch overlapping bytes;
- in memory mode the same manifests are mapped from file offsets/VAs to the
  suspended child's ASLR-safe RVAs and verified against the live image before
  any byte is written; no patched `.exe` is created;
- in `--copy` mode the output is cached as `<first-mod>-<modset hash>.exe`,
  where the hash covers the patch bytes as well as the names and versions, and
  an existing file with different contents is never overwritten;
- `PEBBLE_HANDED_OFF=1` is set for the launched client, so the updater cannot
  hand off to the installed build and silently discard the patch;
- the packaged patches reproduce `unlock_1207.patch_image()` byte for byte, and
  the memory patch plan reproduces the same bytes through the PE section map.

Adding a mod means writing a second package; the launcher takes
`--mod FILE.pbmod` repeatedly and applies them all in order.

### `test-realm.pbmod` (opt-in, unverified)

Skips the `/test` owner gate so the handler runs its local scenario instead of
printing `The private test realm is only available to the server owner.`:

```
0x14014c86c  cmp byte [rcx + 0x3790], 0
0x14014c873  je  0x14014c88b        ; message arm -> NOPed
```

`client+0x3790` is only ever written by the internal `PBTEST.4` event, which a
stock session never sees. This package is **separate** because the realm switch
it unlocks saves, swaps and restores realm state locally, and its return path
has never been exercised in a real client. Add it only for a throwaway profile:

```powershell
mods\pbmod.cmd --mod mods\clientside\packages\creative-unlocker.pbmod `
               --mod mods\clientside\packages\test-realm.pbmod --launch --saves D:\tmp\s
```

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

## `tp-command.pbmod` - coordinate teleport without a client gate

Stock clients only accept `/tp home` or `/tp <player>` on the normal
dispatcher path (and that route is itself behind local session/state checks),
while the coordinate form `/tp <x> <y> <z>` lives in the operator-gated block.
Plain `.tp x y z` chat never reaches it at all. This package hooks the chat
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

`v-trigger.pbmod` uses the separate `.pdata` padding (stub at `0x142544a48`)
so it can be combined with `tp-command.pbmod` in one patched client. The
launcher's default `--mods-dir mods/clientside/packages` applies every shipped
package together; `mods\pbmod.cmd --dry-run` verifies the complete set.

Every other message follows the original branch (`/` to the slash dispatcher,
anything else to plain chat including invalid `.tp` forms), so the proxy still
answers malformed `.tp` with its usage line. The hook bypasses the client-side
operator/state gate; it grants no server permission, but client position is
authoritative and the server receives the resulting `pose_motion`. Requires the
exact 2026121207 build (`8ade0046...5610`).

## `summon-unlocker.pbmod` - `/summon` in connected sessions

In a connected realm the length-7 command arm at `0x140069553` only matches
`/friend` and `/unmute`; `/summon` falls through to
`That command is unavailable in this session.` The alternate local parser
already contains the `/summon item <item> [count] [x y z]` handler
`0x1400651d0` (same dispatcher arm as `/spawn`), so this package redirects the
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
with `tp-command.pbmod` (which uses `.text` at `0x140038e17`, ending before our
dot-hook at `0x140038e32`). `.s <mob> [args]` is consumed client-side and calls
the same local summon handler as `/summon`, so mobs spawn only on this client
and nothing is sent to the server/proxy. The first argument is matched against
the client's 35-name summon table (`item` excluded, so `.s item ...` and numeric
item specs still reach the proxy's item path; `jelly`/`fire_jelly`/`water_jelly`
are treated as mobs, use `.s item jelly` for the item). Other commands,
including `/friend` and `/unmute`, keep their original paths. Requires the exact
2026121207 build (`8ade0046...5610`).

## `god-mode.pbmod` - `.godmode` damage immunity (`.god` alias) and `.heal`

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
`.rdata` caves used by `tp-command` and `summon-unlocker`, so all four packages
can be combined.

## `speed-command.pbmod` - `.speed 1-5` speed stat

`.speed <1-5>` (or `/speed <1-5>`) sets a local speed-stat multiplier from
1x to 5x. The chat hook at `0x140038e29` (after the `.godmode`/`.god`/`.heal` hook and
before the `/` dispatcher) parses the level, updates the factor in the `.tls`
section padding, prints `Speed set.`, and consumes the line. The stat hook at
`0x14022c999` multiplies the per-tick speed stat store (`client+0xe6c4`, the
same stat Boots of Swiftness raises by `+0.25` to 125%) by that factor, so the
Equipment screen percentage and actual walking scale together and the
recompute cannot overwrite the value. Invalid values keep the normal chat path.
The multiplier resets to 1x when the client restarts.

## `tpa-unlocker.pbmod` - Magic Mirror gates for `/tpa`, `/visit`, `/home`

The 1207 client tracks the server's Magic Mirror capability in
`client+0x3bc0` (and the home mirror state in `client+0x3bc8`). A server that
does not send the internal `PBFRTV` capability event - including the official
server and the local emulator - leaves those bytes zero, so `/tpa` answers
`Teleport requests need a Magic Mirror on this server.`, `/visit` fails its
helper re-check, and `/home` can refuse. The `creative-unlocker` package already
NOPs the `/visit` dispatcher gate at `0x14006a093`; this package patches the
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
disables it), but the clientside package is what lets a probe/stock client use
the capability branch (and works even with a full inventory or without the
item).

The local emulator (and `_re/start_local.ps1`) also injects Magic Mirror item
500 into login progress by default (`PEBBLE_GUEST_MIRROR=0` disables it), so a
stock client can use the item fallback. `welcome.mirror:true` does not set
`client+0x3bc0`. Keep this package for the capability branch, the friends list,
a full inventory, or a server without login-progress injection.

It grants nothing by itself: the request still goes to the server as
`teleport_request`, and the target still has to accept with `/tpaccept`. The
emulator answers both, including the realm switch when the two players are in
different realms.

## `slash-prefix.pbmod` - `/` as the custom-command prefix

Hooks the connected chat-submit path at `0x140038e0f` (replacing the
`mov rdi, [rsp+0xf8]` instruction just before `tp-command`'s hook) and rewrites
input before the existing dot-command hooks run:

| input | result |
|---|---|
| `/foo ...` | first byte rewritten to `.`, then continues through `.tp`/`.godmode`/`.god`/`.heal`/`.speed`/`.s` and the proxy dot commands (for example `/d <item>` → `.d`, `/drop <item>` → `.drop`) |
| `//foo ...` | one leading `/` stripped in place, so the stock slash dispatcher receives the vanilla `/foo ...` command |
| `/c` | always local creative (calls the client mode-apply routine `0x140268ce0` with creative, and clears the spectator flag `client+0x5ec9`) |
| `/s` | local survival (same routine, survival flag) |
| `/s <mob ...>` | falls through the generic rewrite to `.s <mob ...>`, so the existing summon hook still spawns the mob |
| `/fly` | left as `/fly` so the stock client `/fly` handler runs (creative gate, `client+0xe6e1` toggle, `Flying.`/`Landed.` notices) |
| `/clearchat` | left as `/clearchat` so the stock client chat-clear handler runs |
| `/cc`, `/cls` | exact aliases that call the stock slash dispatcher with `/clearchat` directly (no buffer rewrite/free issues) |
| `/gold <n>` | parses a decimal amount, writes it to the client coins field `client+0x70c0`, and prints `Gold set.` |
| `/summon ...` | rewritten to `.s ...` so the local summon handler stays reachable through the existing `.s` hook |
| `/spawn` | reads the client's stored spawn point at `client+0xeadc` and applies the same position/state reset as the client coordinate teleport (`0x140077e20`), then prints `Respawned.` |
| `/hub` | generic rewrite to `.hub`; the proxy maps `.hub` to the normal Hall `join` (the local server also handles `.hub` directly) |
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
`/spawn`, `/gold`, and `/cc`/`/cls` helper live in the unused `.idata` padding
at `0x1426df25c`, `0x1426df340`, and `0x1426df3a6`. Both section virtual sizes
are raised to their raw sizes and marked executable. The hook only uses the `.xdata`/`.idata`
padding and the single instruction at `0x140038e0f`, so it combines with every
other shipped package.

## `full-illumination.pbmod` - full terrain illumination

The Hall's dark dimension lighting ignores the normal `/time` clock. This
package patches the embedded terrain WGSL text in `.rdata` at
`0x1421d47a0` (file offset `0x21d23a0`): the 161-byte `fn curve` function is
replaced in place (same length, 96 spaces before the closing brace) with
`return vec3<f32>(1.0);`. Every terrain/entity light level then maps to full
brightness in the Hall and all other realms, while face shading and corner AO
remain unchanged. No code is executed and no section headers change; it
combines with all other packages.
