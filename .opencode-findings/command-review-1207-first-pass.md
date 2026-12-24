# Initial independent review of command drafts — Pebble 2026121207

Scope: targeted read-only checks, not a complete audit. Inspected the installed 1207 PE (SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`) with `pefile` and `capstone`. No client attach, service restart, live save, capture, asset, or shader inspection. All behavior is static and remains unverified in-game.

## Confirmed corrections

1. **File-offset/VA mapping is section-dependent.** The 1207 PE headers give `.text` RVA `0x1000`, raw offset `0x400`, so `VA = file offset + 0x140000c00`; `.rdata` RVA `0x1f19000`, raw offset `0x1f16c00`, so `VA = file offset + 0x140002400`. The earlier untracked `docs/COMMANDS.md` presented the latter as a universal mapping. It has now been corrected.
2. **`/trim` bound-mask bit 11 is not set.** `.opencode-findings/command-1207-trim.md:196` says `0x8018 (classes 3,4,11,15)`. At `Pebble.exe(1207):0x140ea9d27`, bytes `b818800000` disassemble to `mov eax, 0x8018`; at `0x140ea9d43`, `d3e8` is `shr eax, cl`; at `0x140ea9d4d`, `2401` is `and al, 1`. The set bits among indices 0–15 are **3, 4, 15**, not 11. The `/trim` apply loop also reports an earlier class range check; this correction describes the mask, not a runtime equip test.
3. **The completion table is not 36 mob types.** `docs/ENTITIES.md:12-17` documents 36 completion strings, including a separate `item` path. The `/summon` row in the command draft previously called it a 36-entry mob list; it is now qualified. No numeric entity-type ID follows from this table.

## Confirmed local instruction evidence — limited scope

- `/wear`: `Pebble.exe(1207):0x14006a6ec` `cmp dword ptr [r14], 0x72616577`; `0x14006a6f3` `je 0x14006bfe2`.
- `/trim`: `Pebble.exe(1207):0x14006a713` `cmp dword ptr [r14], 0x6d697274`; `0x14006a71a` `je 0x14006e3f4`.
- `/fire`: `Pebble.exe(1207):0x14006a7c1` `cmp dword ptr [r14], 0x65726966`; `0x14006a7c8` `je 0x14007111a`; `0x140071127` `call 0x1401349e0`.
- This establishes the comparisons and immediate branch/call targets, **not** every path or gate leading to them. An outer dispatcher check is visible at `0x14006880a` (`cmp dword ptr [rsi + 0x39c8], -1`) and `0x140068811` (`je 0x140069e7e`), but a full control-flow proof for `/wear` and `/trim` was not undertaken here.
- The peculiar `/trim cape` claim is supported by targeted branch inspection: `0x14007faf7` compares `cape`, then falls through to `0x14007fb21` writing selector class 5; `0x14007fb56` compares `cape` again and `0x14007fb62` enters the second selector-append path. Whether these class numbers represent the reported equipment fields in every context still requires the separately traced mapping and runtime validation.

## Review cautions

- `.opencode-findings/command-1207-wear.md:15-17` asserts no realm or other gate, but `:152` explicitly says dispatcher-level gating is UNKNOWN. Keep outer gates unknown until traced. A handler-only scan cannot establish whole-command availability.
- `.opencode-findings/command-1207-trim.md:27` concludes that a command absent from two multiplayer name arrays can never reach the chat layer. Table absence alone is not a complete proof of routing or forwarding behavior. The draft is explicitly marked unreviewed.
- `.opencode-findings/command-1207-fire.md:96-99` makes an exclusive-writer assertion from one exact byte-pattern search. Alternate register encodings, stores of different widths, copies and indirect writes are not ruled out by that pattern alone. Likewise, absence of a direct sound/network call does not rule out effects in callees; investigate before publishing absolute claims.
- `.opencode-findings/command-1207-trim.md:97-100` asserts that the same trim in another world necessarily has a different hashed stored value. A finite hash can collide; the documented arithmetic alone does not prove uniqueness or world-binding enforcement.
- Many remaining rows in `docs/COMMANDS.md` use abbreviated 'no gate' language and require per-path review. This pass did **not** independently verify the command reports as a whole. Do not promote the draft to a published reference without review, and do not push local commits carrying shader comments.
