# Entity identifier review — 2026121207

Target: installed `Pebble.exe` build 2026121207, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`. Read-only binary inspection and isolated Unicorn emulation; no game/client, save or network interaction.

## Correction to separate worker's report

`.opencode-findings/entity-proper-ids-1207.md:20-34` asserts that only the listed legacy names are accepted by `/summon`; lines 132–135 specifically assert that `jelly`, `potling`, `gazer` and `lurker` reach the error block. This is **not established and conflicts with an earlier separate parser path**: at `0x140065317`, the handler calls `0x140ef8af0`; at `0x14006531c`–`0x140065320`, `al == 0xff` selects later fallback paths and other results are saved in `ebp`. At `0x1400655c3`–`0x1400655c6`, `mov r8d, ebp; call 0x140f6cf40` passes a successful result to a different spawn routine. Offline emulation starting after the first matcher's lowercase helper finds `jelly=4`, `potling=15`, `gazer=24`, and `lurker=22`; see `_re/entity_kinds.py` and `docs/ENTITIES.md`. This proves the path cannot be excluded based solely on the subsequent legacy matcher, but not in-game outcome or exact complete accepted set.

## Distinct spawn-branch values

The legacy branch at `0x14006687c`, tested after lowercasing, yields `pig=3`, `skeleton=4`, `red_skeleton=4`, `goblin=5`, `mage=6`, `goblin_mage=6`; `jelly`, `trader`, and `nonsense` reach the legacy error arm. Emulation stops on `0x140066a9d` (success) or `0x1400668c9` (failure). At `0x140066bfe`–`0x140066c00`: `mov edx, ebp; call 0x140f38d60`. The callee starts with `0x140f38d92: mov ebx, edx` and includes `0x140f392e0: mov byte ptr [rax + rcx + 0x2a9], bl`.

The other matcher returns the 0–25 values documented in `docs/ENTITIES.md` and passes them to `0x140f6cf40`, then `0x140f1bc60`, which writes the byte at output `+0x2d8` (`0x140f1bffc`). These overlapping number ranges are **distinct** code spaces; neither is proven a network/save or unique instance ID. No claim is made that matching names produce identical spawned states.

## Death-cause matcher

The `0x140cb1000` code, given output pointer in RCX, an exact ASCII string pointer in RDX, and length in R8, was emulated to return with isolated memory and a synthetic stack. For every one of the 42 strings extracted from the hash-pinned `DeathCause` label table, the output bytes are `00, index`, where index is 0 through 41 in table order. Empty input, uppercase `PIG` and `not_a_cause` yield `00 29` (41), also the result for `unknown`. At `0x140cb1bf5`–`0x140cb1bfd`, the fallback writes 0x29 to byte 1 and zero to byte 0 then returns. This is a death-cause-label namespace, not a mob ID; the wire/save representation and complete accepted-name set remain unproven.

## Verification

`python _re/entity_kinds.py --check` validates both documented spawn tables, the 42 death-cause outputs, and negative controls. `python -m unittest _re.test_entity_kinds _re.test_entity_catalog _re.test_item_catalog` passed 76 tests. All new entity research/doc changes are local and uncommitted. The raw worker report remains unchanged and must not be published uncorrected.
