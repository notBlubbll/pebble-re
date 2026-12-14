# Mods

- [`private_server/commands`](private_server/commands/) contains local emulator
  command policies. These do not grant privileges on the official server.
- [`mitm/commands`](mitm/commands/) contains opt-in client/proxy bridges. `/v`
  is restricted to an explicitly configured local emulator endpoint.
- [`clientside`](clientside/) contains patches applied to a **copy** of the game
  executable. `unlock_1207.py` removes specific client-side command gates in build
  2026121207; it never touches a running process or grants server permissions.
  See its README for the address-level evidence.
- [`commands`](commands/) is reserved for commands that are not specific to one
  of those environments. It is currently empty of executable mods.

There is no automatic mod discovery or arbitrary code injection. Each supported
mod is wired explicitly and documented. See [`docs/PROXY.md`](../docs/PROXY.md)
and [`docs/LOCAL_SERVER.md`](../docs/LOCAL_SERVER.md); do not test against
valuable accounts, worlds, or inventories.
