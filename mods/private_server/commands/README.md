# Private-server command mods

`v.py` contains the emulator's optional spectator visibility policy. It is not
a guarantee that a client removes an already rendered player, or that every
other information channel conceals the player. See `docs/PROXY.md`.

`test_realm.py` currently rejects `/test` snapshot pages safely. Successful
enter/return semantics and the client capability event remain unresolved; it is
not a working `/test` mod and does not inject into client memory.
