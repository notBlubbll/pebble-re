# The reconnect crash at `Pebble+0x3EE176` (2103)

Three 2103 client crashes on 2026-12-22/23 share one signature: an access
violation at `Pebble+0x3EE176` (`cmp dword [r13], -1`) with `r13 = 0`,
`rbx = 0xff` (the event tag) and `r12 = 0x1e`, inside the per-frame update
`0x1403CF4C0`, always 10-90 s after the client lost its server connection and
a reconnect attempt failed. The callers unwind through `Pebble+0x378757`
(`mov rcx, r13; call 0x1403CF4C0`), the window proc and `main`.

## Cause: the chat-notice hook's skip exit on 2103

The 2103 `chat_notice.dispatch` hook (znw `mods/chat_notice`, native manifest
`manifest-2103.json`) sits at `0x1403D4C51`, whose instruction is
`mov r13, [rsp+0xd8]` (`4c 8b ac 24 d8 00 00 00`), with `skip_va =
0x1403D31CE` - the message-loop head.

- `r13` is callee-saved and the message loop keeps its live pointer in
  `[rsp+0xd8]`. The arm reloads it at the hook site *because* `r13` is not
  meaningful before that instruction (`0x1403D4C59` immediately does
  `cmp dword [r13], -1`).
- `ACTION_SKIP` jumps straight to the loop head, so the reload never runs.
  The mid-function (`jmp`) trampoline restores `r13` from its saved context
  (`mods/native/pebble_native/src/trampoline.rs`), i.e. the pre-hook value -
  the error arm's stale `r13` (0).
- The next event dispatch that uses `r13` (the `0xff` arm at
  `0x1403EE176`) then dereferences 0.
- On 1602/2001 the displaced instruction is `mov rax, [rsp+...]` - a volatile
  register - so the same skip design was harmless. The 2103 port also wrote
  the replay into `rax` instead of `r13` in its Python stub/helper.

Crash dumps show the split: at the fault `r13 = 0` while `[rsp+0xd8]` is a
valid stack pointer (`0xba9ea5a0`, `0xa7ea660`, `0x87b8dea550`).

## Fix

- znw `mods/chat_notice/native/mod.rs`: new slot
  `PEBBLE_CHAT_NOTICE_SKIP_R13_SLOT` (`0xd8` on 2103); on `ACTION_SKIP` the
  handler writes the arm value into `JmpContext::r13` before returning, so the
  trampoline restores it.
- `mods/chat_notice/chat_notice_1602.py` (2103 table): the stub/helper replay
  `mov r13, [rsp+0xd8]` on both exits, and every skip exit shares one replay
  tail.
- Tests: the Rust unit test `skip_restores_the_displaced_callee_saved_register`
  and the unicorn test
  `test_2103_restores_the_displaced_callee_saved_register_on_both_exits`.

## Residual risk

The crash could not be reproduced from a throwaway client against the parity
stack (the client resets its own socket a second or two after every welcome,
with or without mods), so the fix is verified by unit/differential tests and
the dump evidence, not by a re-run of the exact crash. A callee that clobbers
`r13` would be the alternative mechanism; every mid-function trampoline
restores `r13`, and `back_command.rs`'s `lateout("r13")` damage shim runs only
on `.kill`.
