# Mods

Everything here runs on **our** side of the wire. None of it modifies a server
we do not own.

| folder | what it is | runs where |
|---|---|---|
| [`clientside`](clientside/) | `.pbmod` packages plus the patcher that built them. Patches a **copy** of `Pebble.exe`. | your machine, on the game file |
| [`mitm`](mitm/commands/) | opt-in behaviour in `_re/proxy.py`, the TLS proxy on `127.0.0.1:28443`. | your machine, between client and server |
| [`private_server`](private_server/commands/) | policies inside our emulator `_re/server.py`. | the emulator you host |

There is no automatic mod discovery, no code execution from a package, and no
memory injection into a running game. Each mod is wired explicitly and
documented; see [`MOD_COMMANDS.md`](../MOD_COMMANDS.md) for the full command
reference and [`docs/PROXY.md`](../docs/PROXY.md) /
[`docs/LOCAL_SERVER.md`](../docs/LOCAL_SERVER.md) for behavior details.

## Launcher

```powershell
mods\pbmod.cmd                 # list the shipped package and its patches
mods\pbmod.cmd --dry-run       # verify against the installed build, write nothing
mods\pbmod.cmd --launch --saves D:\tmp\saves --server 127.0.0.1:28444
```

A `.pbmod` is a ZIP carrying only `mod.json`: a target build hash and
same-length byte patches. Loading it cannot execute anything.

## Scope

- Client-side gates and local commands: possible, documented per address.
- Our own emulator's rules: possible, and the only place server-side behaviour
  can actually change.
- The official server's decisions: **not** moddable. Its permissions, item
  authorisation and game mode stay authoritative; we can only change what our
  own client sends and displays, and must not pretend otherwise.

Do not test against valuable accounts, worlds or inventories.
