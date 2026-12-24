# Addendum - mirror and test-realm owner gating (build 2026121207)

Companion to `.opencode-findings/home-command-1207.md`. Target: installed
`Pebble.exe` build 2026121207, SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Read-only static analysis; no state modified.

## Corroboration from the user observation

User reports: `/tpa` works when an actual Magic Mirror is present in-world.

This independently corroborates the static finding that the mirror possession check is the
inventory item check `sub_14107cd10(inventory, 0x1f4)`:

- `/tpa` queue helper `sub_1400dfee0`:
  `if (*(arg1 + 0x3bc0) == 0) { arg2.w = 0x1f4; rax_1 = sub_14107cd10(arg1 + 0x6d50, arg2.w); }`
  then `if (*(arg1 + 0x3bc0) != 0 || rax_1 != 0) { ... queue teleport request ... }`.
- `/home` arm at `0x140069d61` uses the same call:
  `if (sub_14107cd10(&result_12[0x6d50], 0x1f4) == 0)` -> print
  `§cYou can't use /home here unless you have a magic mirror.`

Status: `0x1f4 = magic_mirror` is now strongly corroborated by the in-world observation
(previous status: inferred from `docs/ITEMS.md:259` and the message text). The numeric registry
order itself is still not recovered.

## `/home` gate - established

- Allowed when the current `RealmKey` is a Home realm (`client+0x3bc8` discriminant `1`) or when
  the inventory counter for `0x1f4` is non-zero.
- Otherwise the client prints the mirror message and returns; it does not send a join.
- `welcome.mirror` is a server bool (`PROTOCOL.md:53`) but is not read on this path.

## `/test` owner gate - established vs uncertain

- Established: `sub_14014c860` first checks `if (*(arg1 + 0x3790) == 0)` and prints
  `The private test realm is only available to the server owner.` (`0x141f3f6d7`), then returns.
- Established: the only direct writer of `0x3790` in `.text` is
  `0x1402acc49 mov byte [rax+0x3790], 0x1`, reached from a compare against
  `0x5042544553540004` (bytes `PBTEST` + u16 `4`) at `0x1402a9cc8`.
- Established: the local emulator's `{"type":"operator","op":true}` does not set `0x3790`;
  no handshake config field in the local server grants it.
- Inferred, NOT verified: `PBTEST` is the dispatch tag for `test_realm_changing`, so a server
  sending `{"type":"test_realm_changing"}` would set the owner flag. The tag-to-name mapping
  was not independently proven, and sending it unsolicited has not been tested.

## Creative test realm / mirror interaction - uncertain

- Reaching the test realm requires the `0x3790` owner gate.
- Inside it the realm key is the keyed dimension form whose key string begins
  `.creative-test:` (constant in `sub_14029be80`), so the `/home` arm does NOT get the
  `RealmKey == Home` bypass and still needs `magic_mirror` unless creative inventory can
  provide one.
- Whether the private test realm bypasses the live creative inventory whitelist
  (`This item can't be created in a live world.` / `Live creative inventory is unavailable right now.`,
  blobs `0x141f4509d` / `0x141f450c8`) is unverified.

## Practical wire-only options (no binary edits)

1. `/home`: keep the player in a Home realm, or seed a `magic_mirror` stack into inventory
   through progress/save_progress, a shop grant, a chest or a ground item.
2. `/tpa`: include the target in `roster` (currently the local server only lists the current
   player), and ensure a mirror item or the `0x3bc0` server flag is present.
3. `/test`: no verified config; the only identified path is the `PBTEST`-tagged server message
   (probably `test_realm_changing`). Treat this as experimental.
