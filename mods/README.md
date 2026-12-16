# Mods

Everything here runs on **our** side of the wire. None of it modifies a server
we do not own.

| folder | what it is | runs where |
|---|---|---|
| [`clientside`](clientside/) | built-in Python patches applied to the suspended client's memory by default; optional `.pbmod` export and optional `--copy` exe patching | your machine, on the game process |
| [`mitm`](mitm/commands/) | opt-in behaviour in `_re/proxy.py`, the TLS proxy on `127.0.0.1:28443` | your machine, between client and server |
| [`private_server`](private_server/commands/) | policies inside our emulator `_re/server.py` | the emulator you host |

## Launch with mods

From the repository root:

```powershell
mods\launch.cmd --dry-run          # verify the installed 2026121207 build
mods\launch.cmd --launch --local   # local emulator + mods (memory patched)
mods\launch.cmd --launch --proxy   # local proxy + mods
mods\launch.cmd --launch           # official server + mods
```

`mods\launch.cmd` uses the built-in Python mods directly in memory; no `.pbmod`
files are required and the installed executable is not modified. `--copy` is
the optional on-disk patched-exe mode.

See [`clientside/README.md`](clientside/README.md) for the docs hub,
[`clientside/LAUNCHING.md`](clientside/LAUNCHING.md) for manual recipes,
[`clientside/LLM.md`](clientside/LLM.md) for agent instructions,
[`MOD_COMMANDS.md`](../MOD_COMMANDS.md) for the command reference, and
[`docs/PROXY.md`](../docs/PROXY.md) / [`docs/LOCAL_SERVER.md`](../docs/LOCAL_SERVER.md)
for proxy and emulator behavior.

## Scope

- Client-side gates and local commands: possible, documented per address.
- Our own emulator's rules: possible, and the only place server-side behaviour
  can actually change.
- The official server's decisions: **not** moddable. Its permissions, item
  authorisation and game mode stay authoritative; we can only change what our
  own client sends and displays, and must not pretend otherwise.

Do not test against valuable accounts, worlds or inventories.
