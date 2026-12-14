# Private-emulator proxy command mods

`v.py` implements the opt-in per-connection `/v` request state and limits its
upstream to explicit IPv4 loopback. `v_bridge_1207.py` can produce a separate
version-locked client executable that emits the proxy trigger. Neither file
modifies a running process. The bridge and visible effects remain unverified in
a real game client; see `docs/PROXY.md` before testing.
