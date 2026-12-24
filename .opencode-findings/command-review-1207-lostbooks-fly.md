# Independent command review: `/lostbooks` and `/fly`, build 2026121207

Target: installed build SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`. PE parsing and targeted static disassembly, plus read-only byte-level checks in `_re/test_command_literals.py`. No client attach, service restart, account, save, asset or capture access. The remaining claims in the workers' reports are not independently reviewed.

## Correct the `/lostbooks` worker report

`.opencode-findings/command-1207-lostbooks.md` asserts the dispatcher spells the names `lossbook` / `lossbooks` and the advertised `/lostbooks` is therefore wrong. **That arithmetic is incorrect.**

- `0x14006a9d4: movabs rax, 0x6b6f6f6273736f74` loads little-endian `tossbook`; `0x14006a9e7: 48 05 f8 ff ff 00` is `add rax, 0x00fffff8`, a **positive 32-bit immediate**, not -8.
- The result is `0x6b6f6f6274736f6c`, whose little-endian bytes are `lostbook`. Adding -8 instead would yield the different bytes `lossbook`; the carry from `0x00fffff8` increases the fourth byte from `s` to `t`.
- `0x14006a9ed: cmp qword ptr [r14], rax`; `0x14006a9f8: je 0x14006dbae` checks the eight-byte spelling. The nine-byte case uses the same positive addition at `0x14006b1ab`–`0x14006b1b5`, compares the eight-byte value at `0x14006b1bb`, and compares the ninth byte with `s` at `0x14006b1be`–`0x14006b1ca`; its equality branch also targets `0x14006dbae`.
- `0x140069fea: lea rax, [r13 - 1]`; `0x140069fee: cmp rax, 0xb`; `0x14006a00f: movsxd rax, dword ptr [rcx + rax*4]`; `0x14006a013: add rax, rcx`; `0x14006a016: jmp rax`. Table `0x141f1ba3c`, length-8 and length-9 entries, lead to `0x14006a92f` and `0x14006b0ae` respectively, which contain those comparisons. `0x14006dbb6: call 0x140149250` is in the shared branch target.
- Static result: **`lostbook` and `lostbooks`**, not `lossbook` / `lossbooks`, are the relevant compared literals in these branches. This does not establish that every session can reach them or prove all handler effects.

`python -m unittest _re.test_command_literals -v` passed three tests for arithmetic, build-pinned instructions and length jump-table/branch targets. The raw worker report remains unmodified as a historical artifact; do not quote its typo claim. `docs/COMMANDS.md` carries the correction.

## Limited `/fly` handler checks

- `0x14006e3b3: cmp byte ptr [rsi + 0xee11], 0`; `0x14006e3ba: je 0x14006e99a`; on the other branch `0x14006e3c3: movzx eax, byte ptr [rax + 0xe6e1]`; `0x14006e3cc: xor cl, 1`; `0x14006e3cf: mov byte ptr [rsi + 0xe6e1], cl`. This checks the handler's nonzero flag and toggle, not all outer dispatch gates.
- At `0x1402aa730`–`0x1402aa748`, an incoming mode byte is converted into two boolean arguments by `cmp bl, 2; sete r8b; test bl, bl; setne dl; call 0x140268ce0`. At `0x140268d09`–`0x140268d1e`, that callee stores 1 at `+0xee11` when `dl != 0`, or the value of `r8b` otherwise. Thus mode bytes 1 and 2 set this handler flag on that path, whereas byte 0 clears it. Naming modes, invocation of this path in specific sessions, and resulting movement behavior were not independently exercised.
- The worker's claim that the command is necessarily handled locally in both single-player and multiplayer is not established merely by absence from named multiplayer arrays or a local handler that does not send packets. Outer routing must be traced separately.
