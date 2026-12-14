# Client-side command mods

These patch a **copy** of the game executable. Nothing is injected into a
running process, nothing is uploaded, and no server permission is granted.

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
  defaulting to `assets/shared-server.json` -> `"Pebble Official"`. A title like
  `Pebble Local` is a label you supplied, not a singleplayer mode switch.
- `/v` is not a client command. A stock client consumes it in the length-2 arm
  (`0x14006945d`) and prints the unknown-command fallback, so it never reaches
  the server. `mods/mitm/commands/v_bridge_1207.py` rewrites that token into a
  reserved ping nonce, but its hook at `0x14006880a` sits on a branch that
  two-character tokens do not take, so no trigger is emitted yet. The server
  side is implemented and verified: a ping with nonce `0x504256414E495348`
  toggles the private visibility mode and is never answered with a pong.
  Until the hook moves to the length-2 arm, use `/gamemode 2` and
  `/gamemode creative` on the emulator, which produce the same server state.
