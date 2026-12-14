# Addendum — bypassing the creative block gate

## The gate, precisely

"Spawn ice but not other blocks" is the **live-world item-creation gate**, which has two
layers, neither of which `/give` goes through:

1. **Server layer** — `creative_stack` requests are checked against a live-creative
   availability list; rejected stacks get `{"type":"error","message":"That stack is
   unavailable in live creative mode."}`. That string is **not in the client** — it is the
   official server's. Ice passes this list; most other blocks fail it.
2. **Client layer** — the client also carries `This item can't be created in a live world.`
   and `Live creative inventory is unavailable right now.` (strings at `0x1f42ccd` region),
   i.e. it knows the difference between a *live* world and the **private creative test
   world** that `/test` opens (`.creative-test:` realm, "your private creative test world").

The gated step is **obtaining the stack** (creative inventory / `creative_stack`). Placing a
block you already hold is a separate `edit_blocks` step the server accepts in creative
(`editable:true`; your capture shows 522 `edit_blocks` → 517 `blocks_changed`).

## The bypass: `/give` is ungated and client-side

Evidence (build 2026121207):
- Dispatcher arm: `cmp dword ptr [r14], 0x65766967` ("give") at `0x14006a2c0` →
  `je 0x14006b9b4`; the arm is just `mov rcx,rsi / mov r8,[rsp+0x40] / call 0x14007ae40`.
  No flag gate on the arm.
- Handler `0x140079ee0..0x14007ae71` = **901 instructions, zero gate references**: no call
  to the test-realm predicate `0x1411b0390`, no reads of `+0x5ec8` (op), `+0x3790` (test),
  `+0x39c8` (route), `+0xee11` (fly). Only inventory/string/alloc helpers. **No packet send.**

So `/give <block> <count>` adds the stack to the local inventory directly, in any realm,
without touching the server's creative-availability list. **This is the way around it.**

Caveat: persistence. Your session took 577 × `progress_rejected "invalid account
checkpoint"`, so a `/give` item may not survive a relog — but it is in your inventory and
placeable for the session.

## Ranked malicious options

1. **`/give <block> <count>`** — primary. Ungated, client-side, works in the live world.
   e.g. `/give stone 64`, `/give ice 64`. (If a block name is refused, try its material id
   form `/give @<material-id>`.)
2. **`/test` → private creative test world** — not "live", so creation is unrestricted.
   Gated by the test-owner flag `+0x3790` (set by the PBTEST record), which the stock proxy
   does not inject — see the proxy tool below for forcing it.
3. **Proxy-forged grant / alias** — the proxy is MITM and already injects
   operator/game_mode; `creative_bypass_proxy.py` (below) adds a creative-stack id alias and
   can force the test-owner latch.
4. **`edit_blocks`** — placing is not the gated step; only obtaining into inventory is.

## Proxy tool

`creative_bypass_proxy.py` is a drop-in replacement for `_re/proxy.py` (same port/TLS/logging)
that adds, env-gated:
- `PEBBLE_GIVE_MAP="stone=100,ice=100"` — rewrite `creative_stack.item` through an alias map
  so a blocked block can be requested as an allowed id.
- `PEBBLE_PROXY_FORCE_TEST=1` — after `welcome`/`joined`, inject the internal test-owner
  state so `/test` is reachable (best-effort: injects an `operator`-style frame; the PBTEST
  record's exact wire producer is still unverified, so treat as experimental).
- Suppresses the server's "unavailable in live creative mode" error so it doesn't surface.

Run it instead of the stock proxy:
```
python C:\Users\502ch\Downloads\pebble-re-run\creative_bypass_proxy.py
# then connect as usual (PEBBLE_SERVER=127.0.0.1:28443)
```