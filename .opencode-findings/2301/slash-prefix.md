# slash-prefix: 2103 -> 2301 port

Branch `2301-pins-slash`, worktree
`C:\Users\User\AppData\Local\Temp\opencode\pebble-re-2301-pins-slash`.

Files touched: `mods/clientside/src/slash_prefix_1207.py`,
`_re/test_slash_prefix_1207.py`.

## Identity

- 2103 (plan source): `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe`,
  SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`.
- 2301 (target): `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`,
  SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
  54,808,064 bytes, ImageBase `0x140000000`.

Interpreter: `C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe`.

## Method

Every pin was derived by one of: normalized match of the 2103 fragment in
2301 (`match.py`), masked byte scan (`myscan.py`), string anchor, or
instruction-level comparison with capstone. Nothing was copied from a delta.
After the port a verification pass (`verify_pins.py`, scratch) checked, on the
pristine 2301 exe:

1. every displaced `ORIGINAL` against the exe bytes at its hook,
2. every code target is an instruction boundary of its containing function
   (swept from the function start found in `rust_module_map_2301.json`, never
   from the target itself),
3. the `/clearchat` string,
4. every cave slot is mapped and zero (`cavecheck.py`).

Result: no failures (the only `cavecheck` complaint is `slot-cont`, see
"Inherited quirk" below).

The 2103 structure was then mirrored exactly: `_H2301` nested table,
`_build_helper_2301`, the `_make_*_2301` builders, and a `"2301"` nested
`BUILDS` entry. The 1602 base constants and the 2001/2103 tables are
untouched.

## Address map (2301 pins and evidence)

Chat-submit chain - one function, uniform delta +0x580 from 2103
(normalized matches + instruction-level comparison; agrees with
`docs/builds/2301/drift.md`).

| name | 2103 | 2301 | evidence |
|---|---:|---:|---|
| CHAIN | 0x1400788F0 | 0x140078E70 | call target of DECLINE_CALL_HOOK |
| HOOK (`call trim`) | 0x14007896D | 0x140078EED | drift: moved, unique normalized match; bytes `e88ed5b100` = `call 0x140b96480` |
| RESUME | 0x140078972 | 0x140078EF2 | HOOK+5 |
| REPLACE_HOOK | 0x14007898B | 0x140078F0B | drift: `slash_prefix.router` moved; bytes `4889c64889d7` |
| REPLACE_RESUME | 0x140078991 | 0x140078F11 | hook+6 |
| EPILOGUE | 0x140078DE8 | 0x140079368 | `je` target after the hook; identical prologue and frame (`[rsp+0x540]`) |
| CHAT_PATH (god chat hook) | 0x140078A46 | 0x140078FC6 | `lea rax,[rsp+0x190]` immediately before DECLINE_MARK_HOOK, same shape as 2103 |
| DECLINE_MARK_HOOK | 0x140078A4E | 0x140078FCE | drift: moved, unique normalized match; bytes `48898424c0030000` |
| DECLINE_MARK_RESUME | 0x140078A56 | 0x140078FD6 | hook+8 |
| TRIM | 0x1414DC850 | **0x140B96480** | call target at HOOK; identical prologue `565755534889c84c8d04114885d20f84` |

Other anchors:

| name | 2103 | 2301 | evidence |
|---|---:|---:|---|
| PRINTER | 0x14032BDB0 | 0x14032B0A0 | identical prologue `4157415641554154565755534881ecf8` |
| MODE_APPLY | 0x14038EC40 | 0x14038DE80 | identical prologue `415741564154565755534881eca0` |
| DISPATCHER | 0x1404000B0 | 0x1403FF380 | call target at 0x140078F1A; drift: unique normalized match |
| DISPATCH_REPLAY | 0x1404000B6 | 0x1403FF386 | +6 (`push r12`) |
| ROUTE_HOOK | 0x14004CE90 | 0x14004D230 | drift: `chat-route-hook` moved, unique normalized match; bytes `41803e2f0f85d7040000` |
| ROUTE_COMMAND | 0x14004CE9A | 0x14004D23A | +0xA (`mov rcx,rdi`) |
| ROUTE_CHAT | 0x14004D371 | 0x14004D711 | `jne` target of the displaced test; plain-chat path `mov rcx,r14; mov rdx,r15; call trim` |
| DECLINE_CALL_HOOK | 0x14004CEA3 | 0x14004D243 | drift: moved, unique normalized match; bytes `e828bc0200` = `call 0x140078e70` |
| DECLINE_CLEANUP / SEND_CLEANUP | 0x14004F45F | 0x14004F7FF | `jmp` target right after the call |
| SEND_HOOK | 0x14004F083 | 0x14004F423 | +0x3A0; bytes `80bfa212010000` (`[rdi+0x112a2]`, chat-channel latch) |
| SEND_RESUME | 0x14004F08A | 0x14004F42A | hook+7 |
| TICK_HOOK | 0x1403434EF | 0x14034281F | anchored by the speed-helper call sequence; bytes `498b8f50190000` |
| TICK_RESUME | 0x1403434F6 | 0x140342826 | hook+7 |
| CLEARCHAT_STR | 0x142710E39 | 0x1426F2339 | string anchor: `b"/clearchat"` |

The 2103 relatives ROUTE_ORIGINAL (`41803e2f0f85d7040000`), DECLINE_MARK_ORIGINAL
(`48898424c0030000`) and REPLACE_ORIGINAL (`4889c64889d7`) are byte-identical on
2301, but each was re-read from the 2301 exe rather than copied.

## Client fields

The client struct grew; each field is proved at its own 2301 instruction.

| field | 2301 | proving instruction |
|---|---:|---|
| POSITION | 0x19EF4 | `movsd xmm0,[rsi+0x19ef4]` 0x1400EB2C5; `movlps [rsi+0x19ef4],xmm0` 0x14010F3A7 |
| PREVIOUS | 0x19F00 | `movlps [rsi+0x19f00],xmm0` 0x14010F3B6 (right after the position store) |
| VELOCITY | 0x19F0C | `movups [rdi+0x19f0c],xmm0 ; mov dword [rdi+0x19f1c],0` 0x14004C6FF (2103 site 0x14004C35F) |
| YAW | 0x19F18 | `movss xmm0,[rsi+0x19f18] ; movss xmm6,[rsi+0x19f1c]` 0x14007599B, 0x140046797 |
| PITCH | 0x19F1C | same pair; also the zeroed dword after the velocity store 0x14004C6FF |
| SPAWN | 0x19FFC | `movsd xmm0,[rsi+0x19ffc]` 0x14010F38D; `movsd [rcx+0x19ffc],xmm1` 0x1402AB992 |
| SPAWN_Z | 0x1A004 | `movss xmm1,[rsi+0x1a004]` 0x14010F395 |
| RESPAWN | 0x19E04 | `movsd xmm1,[rdx+0x19e04]` 0x14003F8EA |
| RESPAWN_Z | 0x19E0C | `movss xmm0,[rdx+0x19e0c]` 0x14003F8F2 |
| REALM | 0xB510 | `mov rax,[rsi+0xb510] ; cmp rax,-1` 0x1400EEDEC |
| REALM_KEY_PTR | 0xB520 | `mov rcx,[rsi+0xb520]` 0x1400EEE1B (Hall key check) |
| REALM_KEY_LEN | 0xB528 | `cmp qword [rsi+0xb528],0xf` 0x1400EEE11 |
| COINS | 0x1958 | `mov eax,[rdi+0x1958] ... mov [rdi+0x1958],ecx` (coin add) 0x1400462D2 |
| FLY_CAP | 0x1A541 | `cmp byte [r15+0x1a541],0 ... movzx eax,byte [r15+0x19faf]` 0x140047DE9 |
| FLY_TOGGLE | 0x19FAF | same instruction pair |

Derivation notes: SPAWN/RESPAWN are `POSITION + 0x108` / `POSITION - 0xF0`
exactly as on 2103, but pinned from the instructions above, not from that
relation. REALM_KEY_PTR/LEN are REALM+0x10/+0x18. COINS is the field the tick
hook's `mov rcx,[r15+0x1950]` loads 8 bytes before (same relation as 2103).

## Stub sizes vs slots

| stub | size | slot |
|---|---:|---|
| main stub | 0x7E | 0x80 (.xdata +0) |
| shared router | 0x1A | 0x1A |
| chat route stub | 0x12 | 0x12 |
| clear stub | 0x87 | 0x87 (.reloc tail +0x2B0) |
| WE router | 0x71 | 0x72 (.reloc tail +0x338) |
| hub trampoline | 0x30 | 0x56 to the page end |
| decline mark / call | 0x38 / 0x38 | 0x38 / 0x38 |
| dispatch stub | 0x13 | 0x13 |
| spawn / gold | 0x60 / 0x5 | 0xB7 / 0x5 |
| local scan | 0x74 | 0x74 (.pdata +0) |
| miss router | 0x6 | 0x6 |
| helper | 0x44A total (0x3AD code + 0x2D bridges + 0x70 data) | see below |

The WE router had to be tightened by 3 bytes for the 2301 slot (0x72): the
three length compares use `cmp edi,N` (`83ff05`/`83ff08`/`83ff06`) instead of
`cmp rdi,N`. The length is a `usize` below 2^32, so the 32-bit compare gives
identical flags, and the resumes still see the untouched 64-bit rdi.

## Helper cave layout

The helper is one logical instruction stream placed across several zero runs
(every internal reference is rel32 and recomputed). Assigned layout was
`.text +0x325` (0x38B), `.data` (0x70), `.idata +0x200`. **That cannot be
installed**: `pbmod.apply_mods` verifies every patch against the *file* bytes,
and a VA in a mapped zero tail is addressed by its would-be file offset:

| assigned cave | file bytes |
|---|---|
| .text +0x325 (0x142626C75) | only 0x13 zero bytes, then client data (`03` every 0x20) |
| .text +0x360 (0x142626CB0, final correction) | 0x18 zero bytes, then the same client data |
| .data (0x1426BF990) | 0x70 zero bytes |
| .idata +0x200 (0x1434204FC) | 0x112 zero bytes, then data |

So the assigned .text piece fails the dry run immediately (both at +0x325 and
at the corrected +0x360: the zero run there is only a few dozen bytes before
the client's data). I kept every cave
whose file bytes are zero (or that lies past the file end) and split the stream
across them instead:

| cave | capacity | placed |
|---|---:|---:|
| .idata +0x200 | 0x112 | 0x10F |
| .xdata +0xAC (after our slots) | 0x9C | 0x97 |
| .reloc zero run (0x14344AB76, after the decline stubs) | 0x8A | 0x84 |
| .idata +0x65 (before hub-potlings) | 0x83 | 0x82 |
| .data +0x50 | 0x70 | 0x6E |
| .rdata +0xE0 (after the helper data block) | 0x50 | 0x4C |
| .reloc tail +0x3DA (past the trampoline) | 0x26 | 0x25 |
| .rsrc +0x5F | 0x21 | 0x21 |
| .text +0x325 | 0x13 | 0x10 |
| .reloc tail gap 0x14344ACEC (tp-command/god-mode stubs) | 0x24 | 0x1E |

Every one of these slots is in a cave of this family or in a gap between
declared family slots; the exact VAs and capacities live in
`_H2301["HELPER_CAVES"]`. The helper data block (Hall spawn, pending counter,
Hub flag, messages) stays at `.rdata +0x70` (`0x142E39324`), 0x70 bytes.

The last piece has no spare capacity: the split is greedy and the stream ends
exactly at 0x3AD. A future code change will fail loudly ("does not fit")
rather than silently.

## Verification

2301 dry run (`launcher --dry-run --build 2301 --native-mods all`):

```
Verified 34 patches from 5 mod(s), skipped 15
caves 2301: 0 runtime-verified, 23 proposed (...)
```

`skipped slash-prefix` is gone; slash-prefix contributes 27 patches
(`build_pbmod.slash_prefix(src, build="2301")`).

2103 dry run (unchanged):

```
Verified 115 patches from 19 mod(s), skipped 1
caves 2103: 23 runtime-verified, 0 proposed
native hook slash_prefix.router at 0x14007898B -> PEBBLE_TRAMP_SLASH_PREFIX_ROUTER_2103
native hook slash_prefix.tick at 0x1403434EF -> PEBBLE_TRAMP_SLASH_PREFIX_TICK_2103
```

Unit tests:

```
python -m unittest _re.test_slash_prefix_1207
Ran 77 tests ... OK
```

This includes a new `SlashPrefix2301Tests` class that emulates the 2301 chain
(unicorn) exactly like the 2103 one: routing, WE router, /hub /hall /edit arm
and guard, /spawn, /fly, /gold, /c //s, /summon, /cc //cls //clearchat, the tick
snap, plus the pinned client fields and the stub-size checks.

## Open items / follow-ups (not in my file scope)

1. **build_pbmod gate (BLOCKER for a working 2301 mod).**
   `mods/clientside/src/build_pbmod.py` adds the scan/router/route/decline/
   dispatch patches only `if target.id in ("2001", "2103")` (lines 280 and
   692). On 2301 the main stub jumps to `LOCAL_SCAN_ADDRESS`, which is not
   installed, so the chat path would crash despite the dry run passing. It
   needs `"2301"` in both conditions.
2. **.pdata slots.** `pdata_padding` is only 0x70 file-backed; `local-command-scan`
   is 0x74 and `local-miss-router` sits at +0xC0, so both will fail the
   dry-run byte check once (1) lands. Two options: shorten the scan to 0x70
   (replace the two `cmp byte [rsi]` tests with `mov al,[rsi]; and al,0xfe;
   cmp al,0x2e`, which accepts exactly `.` and `/`) and move the miss router
   to +0x74; or re-allocate.
3. **Inherited quirk:** `SLOT_SITE` (tls+0x1B2) and `SLOT_CONT` (tls+0x1B8)
   are 6 bytes apart while the site write is 7 bytes, so the imm8 of
   `mov byte [rip+site],0` shares its last byte with the cont slot. The 2103
   layout has exactly the same overlap (0x1A2/0x1A8); the port keeps it
   unchanged. `cavecheck.py` flags it.
4. `SEND_REPLAY_ADDRESS` (+0x7A) and `SEND_STUB_ADDRESS` (+0x90) are past the
   file-backed part of .pdata; their patches are built but not installed
   (same as 2103), so the dry run does not see them.
5. No `slash_prefix-2301` native manifest exists, so the tick stays a Python
   helper patch (no native supersede on 2301).
