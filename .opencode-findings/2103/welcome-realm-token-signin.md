# welcome names the Hall for token sign-ins too (2103 client)

Date: 2026-12-23. Build: 2026122103 (`Pebble.exe` 54,910,976 bytes, SHA-256
`3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`).

## Symptom

From the server-select / title flow ("Play as <name>" or "Join", not an
in-world auto-reconnect) the 2103 client showed
"Server version or realm unavailable." and dropped the connection 0.6-0.9 s
after the welcome. It never sent `join`.

## Timeline (dev wire log `runtime/logs/server-20261223-134333-164.log`)

- 13:46:35.479 `C>S {"type":"hello","version":4,"name":"znwprobe1","invite":null,"reconnect":"<token>","build":2026122103}`
  (server-select screen, "Join" pressed)
- 13:46:35.860 `S>C {"type":"welcome","version":4,"player":{"id":"7f18...","name":"znwprobe1","realm":{"kind":"home","owner":"7f18..."}},"reconnect":"...","home_seed":3159812862571478938,"home_terrain":33,"mirror":true}`
- then friends, friends_page, roster, name_styles, wearing, outfits, operator,
  join notice; the client sent only `get_player_head_look` (itself) and
  `peek_realm` (the screen's preview) - NO `list_realms`, NO `join`; the
  screenshot showed "Server version or realm unavailable." with Join/Back.
- Same at 13:38:05, 13:38:58, 13:39:00, 13:39:02, 13:39:30, 13:48:02 (every retry).
- Working ticket sign-in (same account, 13:36:29,
  `server-20261223-123617-856.log`): hello with `invite` = ticket,
  `reconnect: null` -> welcome with `realm: {"kind":"hall"}` -> the client
  proceeded and sent `join home` itself at 13:36:31.
- Working in-world token reconnect of the user's game (13:44:49, same log):
  hello(token) -> welcome(hall) -> `list_realms`, `get_progress`, `get_homes`,
  `shop_ask`, `client_info`, `get_player_head_look`, then
  `C>S join {"realm":{"kind":"hall"}}` at 13:44:52.150.

## Official server

235 of 235 captured `welcome` frames
(`rg -a --no-ignore -o -g 'session-*.log' '"type":"welcome".{0,260}' Pebble\_re\captures`)
carry `"realm":{"kind":"hall"}`, reconnects included. The client always chooses
its realm itself in the `join` it sends: an in-world auto-reconnect joins the
realm it stands in, a fresh sign-in joins the menu's choice.

## Root cause

`ZnwPbServer.Core/Server/GameServer.Social.cs` (`HandleHello`) welcomed a
token hello in the remembered realm (`WelcomeRealm`), while only token-less
hellos were folded to the Hall. The 2026-12-22 fix ("a 2103 client drops a
welcome that named a Home") had been limited to `msg.reconnect is null`
(`GameServer.Handle.cs:108-115`, `GameServer.cs:163-166`). A token hello from
the menu therefore named the remembered Home and the client gave up right
after the welcome. Python parity `_re/server.py` had the same condition
(`welcome_realm(state)` + `msg.get("reconnect") is None`).

## Rule implemented

`welcome.player.realm` is ALWAYS the Hall, for every hello (token, ticket,
token-less). The remembered realm is kept as the one-shot post-join move:
after the first `join` of a fresh sign-in the server pushes the player to the
remembered realm (the same push `/home` uses) unless that join already named
it. The first join is the discriminator between the two token flows:

- in-world auto-reconnect: its join is the realm it stands in == remembered
  realm -> no push, it stays exactly where its join lands;
- menu/title sign-in (ticket, token-less, token): its first join is the menu's
  default (Hall or its own Home) -> if it differs from the remembered realm the
  player is moved there once (a ticket sign-in that joins the remembered realm
  itself is already there, no push).

A pending realm from a slot swap is still applied by `JoinRealm` on the first
join and never appears in the welcome.

- C#: `src/ZnwPbServer.Core/Server/GameServer.Social.cs` (HandleHello),
  `GameServer.Handle.cs` (join case), `GameServer.Rejoin.cs` (`WelcomeRealm`
  doc), `GameServer.cs` (`AutoRealm` doc).
- Python: `_re/server.py` (`hello` and `join` cases, `welcome_realm` docstring).

## Tests

- C# `tests/ZnwPbServer.Tests` (`RunRejoinAndRememberChecksAsync`): token hello
  is welcomed in the Hall and is not pushed when it joins the remembered Home;
  a menu sign-in whose first join is its Home is moved to the remembered realm
  (real Hall used, a Creative Home routes the push through the inventory-slot
  reconnect) exactly once; ticket/token-less welcome and restart checks kept.
- Python `_re/test_server_protocol.py`:
  `test_token_hello_is_welcomed_in_hall_and_joins_its_remembered_realm`,
  `test_menu_sign_in_moves_to_the_remembered_realm_after_a_first_join_elsewhere`,
  plus the existing `test_last_realm_*` tests.
