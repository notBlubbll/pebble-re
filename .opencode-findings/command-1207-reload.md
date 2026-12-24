# /reload - Pebble 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`; every
address below is a VA in this 1207 image, the repo-root `Pebble.exe` is the older 1206 build).

Method: read-only static analysis with small targeted reads through the existing helper
`_re/peoff.py` (PE section mapping + exact byte reads). No Binary Ninja session was started,
no client/service was attached or restarted, and nothing except this report was written.
Binary citations are `Pebble.exe:0xVA` followed by the verbatim bytes at that address;
text citations are `file:line` with a verbatim quote.

## Executive summary

`/reload` is help entry 17 (syntax `/reload`, description "rebuild the game and reopen it in
this world"). It has exactly one top-level dispatcher arm (`0x14006ad97`) in the 6-character
token bucket that jumps to `0x14006b003` -> `call 0x140064f00`, and an undocumented alias
`/rebuild` (`0x14006afee`) that falls into the same call. The handler `0x140064f00` first
checks a shared state dword at `client+0x6ce0`: if it is not `-1` it toasts
"§7Already rebuilding..." and returns; otherwise it initialises command state, later spawns a
worker thread and stores a handle pair at `client+0x6ce0`/`client+0x6ce8`, and toasts
"§7Rebuilding... keep playing, the new build opens when it's ready.".

The dispatcher gate is `client+0xee10 != 0` **and** `0x1411b0390(client+0x680) == true`;
decoding that predicate shows it requires a connected `.creative-test:` realm (it compares the
15-byte prefix `.creative-test:` at `0x1411b049d` and finally string-compares the realm-key
suffix). It does **not** read the owner byte `client+0x3790` - that part of the previous
worker's claim is refuted. A further, important complication: the length-7 arm of classifier
`0x1411e3780` (`0x1411e3a44`) returns `al = 0` *only* for `/reload`, and `al = 0` routes to
`0x140069478`, which prints "That command is unavailable in the connected test realm. /test
returns you to your previous realm." So in the very state that passes the main gate, `/reload`
is refused before it can reach the arm; whether the arm is reachable at all in 1207 is
**UNKNOWN** (documented in section 4).

The rebuild machinery is only partly proven: the binary contains the cargo-related literals
`HOME` + `/.cargo/bin/cargo` (not the single literal `$HOME/.cargo/bin/cargo`), the flags
`--color never --release`, the error text "could not run cargo: ", the string `--resume`, and
"could not start the new build: " next to `src/app.rs`. The function `0x140a2b610` exists, but
no reference to any of those strings was found within 0x3000 bytes of it, so the claim that
this particular closure runs cargo and reopens with `--resume` is **UNVERIFIED**. The claimed
`rbx` result encoding (`-2` pending / `-1` success) was **not found** anywhere in the handler
region - no `cmp rbx,-2` / `cmp rbx,-1` - so it stays **UNKNOWN**.

## Claim ledger

| # | previous claim | verdict |
|---|---|---|
| 1 | help entry 17 table rows 34/35, `/reload` VA `0x141f384cf` len 7, description VA `0x141f384d6` len 44, duplicate VA `0x1421579ff` | **CONFIRMED** exactly |
| 2 | sole top-level arm `0x14006ad97`, bucket start `0x14006aaf0`, table `0x141f1ba3c`, jump `0x14006b003` -> call `0x140064f00` | **CONFIRMED** (bucket-start label only partially: it is the first `/create` compare of that chain) |
| 3 | undocumented `/rebuild` alias at `0x14006afee` | **CONFIRMED** |
| 4 | dispatched only when `client+0xee10 != 0` and `0x1411b0390(client+0x680)` true, requiring owner byte `client+0x3790==1` and a `.creative-test:` realm | gate **CONFIRMED**; `.creative-test:` **CONFIRMED**; owner byte `0x3790` **REFUTED**; reachability of the arm **UNKNOWN** (classifier refuses `/reload` in that realm) |
| 5 | in-progress gate `cmp dword [rcx+0x6ce0],-1` -> toast `§7Already rebuilding...` (`0x141f364cb`) | **CONFIRMED** |
| 6 | `§7Rebuilding... keep playing, the new build opens when it's ready.` at `0x141f36488`, len `0x43` | **CONFIRMED** |
| 7 | cargo rebuild closure `0x140a2b610` using `$HOME/.cargo/bin/cargo` with `--release`, reopening with `--resume` (`0x141f94ee4`) | **PARTIAL**: function and all strings exist; literal `$HOME/.cargo/bin/cargo` does **not** exist; no xref from `0x140a2b610` to them found -> cargo/`--resume` linkage **UNVERIFIED** |
| 8 | `rbx` result encoding `-2` pending / `-1` success | **UNKNOWN** - not found in the handler |

## 1. Help entry 17

Table at VA `0x141f394b0` (16-byte rows, row 2n = syntax, row 2n+1 = description):

- `Pebble.exe:0x141f394b0` row 34: `cf 84 f3 41 01 00 00 00 07 00 00 00 00 00 00 00` -> ptr
  `0x141f384cf`, len 7.
- row 35: ptr `0x141f384d6`, len 44.
- `Pebble.exe:0x141f384cf` (7 bytes): `2f 72 65 6c 6f 61 64` = `/reload`.
- `Pebble.exe:0x141f384d6` (44 bytes): `72 65 62 75 69 6c 64 20 74 68 65 20 67 61 6d 65 ...`
  = `rebuild the game and reopen it in this world`.
- Duplicate string copy `Pebble.exe:0x1421579ff` starts
  `2f 72 65 6c 6f 61 64 72 65 62 75 69 6c 64 ...` = `/reloadrebuild the game and reopen it in
  this world/gamemode...` (the second, byte-identical string blob), matching
  `.opencode-findings/command-inventory-1207.md:63`:
  `17 /reload - rebuild the game and reopen it in this world`.

## 2. Dispatcher arm (top-level) and bucket

`Pebble.exe:0x14006ad97`:

```
b8 72 65 6c 6f            mov eax, 0x6f6c6572      ; "relo"
41 33 06                  xor eax, [r14]
41 0f b7 4e 04            movzx ecx, word [r14+4]
81 f1 61 64 00 00         xor ecx, 0x6461          ; "ad"
09 c1                     or ecx, eax
48 8b 74 24 38            mov rsi, [rsp+0x38]
0f 85 82 02 00 00         jne 0x14006b039
e9 47 02 00 00            jmp 0x14006b003
```

`r14` points at the token without its leading `/`, so the compare is `"relo"+"ad"` ==
`reload`. The jump target decodes exactly: `0x14006adb7 + 5 + 0x247 = 0x14006b003`.

`Pebble.exe:0x14006b003`: `48 89 f1 e8 f5 9e ff ff` =
`mov rcx, rsi; call 0x140064f00` (rel32 `-0x610b` from the next instruction `0x14006b00b`),
then `e9 51 17 00 00` jumps away. This is the only call to `0x140064f00` in the whole image
(bulk scan of every `e8` rel32: one hit at `0x14006b006`).

Bucket evidence:

- `Pebble.exe:0x14006aaf0` (claimed bucket start) is the first compare of the chain:
  `b8 63 72 65 61 41 33 06 41 0f b7 4e 04 81 f1 74 65 00 00 09 c1` =
  `mov eax,"crea"; xor eax,[r14]; movzx ecx,word [r14+4]; xor ecx,0x6574` -> `/create`. The
  chain is therefore a 6-character-token bucket, consistent with the claim; the exact bucket
  boundary itself is not marked in the binary (**partially confirmed**).
- `Pebble.exe:0x141f1ba3c` is the dispatch table: its 4-byte entries are signed offsets
  relative to the table base; entry 0 `dc e5 14 fe` = `-0x1eb1a24` -> `0x141f1ba3c - 0x1eb1a24
  = 0x14006a018`, i.e. into the same `0x14006a...` bucket chain region (consistent with
  `.opencode-findings/command-1207-damage.md:197`: `continues to the common parser/dispatch at `0x140069F46` -> table `0x141F1BA3C``).
- "Sole top-level arm": a whole-image scan for the immediate `b8 72 65 6c 6f` finds exactly
  two sites, `0x14006ad97` (this arm) and `0x140081248`, which is an argument compare inside
  `/anims`: `Pebble.exe:0x140081248` `48 83 7c 24 30 06 75 1a ... b8 72 65 6c 6f 33 03 ... 81 f1
  61 64 00 00` against a stack argument, and its failure branch prints the literal at
  `Pebble.exe:0x141f3a2c5` `3a 20 2f 61 6e 69 6d 73 20 5b 72 65 6c 6f 61 64 5d` =
  `: /anims [reload]`. So `0x14006ad97` is the only top-level `/reload` arm.

## 3. Undocumented `/rebuild` alias

`Pebble.exe:0x14006afee`:

```
b8 72 65 62 75            mov eax, 0x75626572      ; "rebu"
41 33 06                  xor eax, [r14]
b9 75 69 6c 64            mov ecx, 0x646c6975      ; "uild"
41 33 4e 03               xor ecx, [r14+3]
09 c1                     or ecx, eax
75 36                     jne 0x14006b039
48 89 f1                  mov rcx, rsi
```

On a match it falls through to `0x14006b003` (`call 0x140064f00`), i.e. `/rebuild` is an
undocumented alias of `/reload` (it is not in the help table; entry 17 is the only reload
entry). The `mov eax,"rebu"` immediate occurs exactly once in the image.

## 4. Routing and gates

Session gate in the dispatcher, `Pebble.exe:0x140068f34`:

```
80 b8 10 ee 00 00 00      cmp byte [rax+0xee10], 0
0f 84 f9 04 00 00         je 0x14006943a
48 8b 8c 24 a0 01 00 00   mov rcx, [rsp+0x1a0]
e8 42 74 14 01            call 0x1411b0390
84 c0                     test al, al
0f 84 e4 04 00 00         je 0x14006943a
```

So the main chain (which contains the `/reload` arm) runs only when `client+0xee10 != 0` and
`0x1411b0390(client+0x680)` returns true. `0xee10` is a session byte set to 1 on entering a
world and 0 on leave (see `.opencode-findings/command-1207-damage.md:200-205`).

`0x1411b0390` decoded (read of `0x1411b0390..0x1411b04f3`):

- `Pebble.exe:0x1411b0399` `80 b9 10 31 00 00 01` `cmp byte [rcx+0x3110],1` (must be 1)
- `0x1411b03a6` `cmp byte [rcx+0x55d0],0`; `0x1411b03b3` `cmp dword [rcx+0x3640],-1`;
  `0x1411b03c0` `[rcx+0x3600] == -1`; `0x1411b03cd` `[rcx+0x3620] == -1`; `0x1411b03da`
  `[rcx+0x3111] == 0`; `0x1411b03e7` `[rcx+0x3113] == 0` - all must pass.
- `0x1411b0484`-`0x1411b049c` require `r14 == [rcx+0x3348]`, `r14 in {0,1,2}`, and
  `[rcx+0x3360] == [rcx+0x3560]` (realm-key length).
- `Pebble.exe:0x1411b049d`: `48 b8 2e 63 72 65 61 74 69 76 48 33 07 48 b9 76 65 2d 74 65 73
  74 3a 48 33 4f 07 48 09 c1` = `mov rax,".creativ"; xor rax,[rdi]; mov rcx,"ve-test:";
  xor rcx,[rdi+7]; or rcx,rax` - the 15-byte realm-key prefix `.creative-test:`.
- Tail `Pebble.exe:0x1411b04db` `e8 78 e8 cc 00 ... 85 c0 0f 94 c0 ... c3` ends in `sete al`,
  i.e. true only when the realm key suffix equals the stored key.

There is **no access to `client+0x3790`** anywhere in `0x1411b0390` (byte-pattern scan for the
disp32 `90 37 00 00` in the function: zero hits) and none in the handler `0x140064f00` either.
The owner-byte part of the claim is therefore **REFUTED**: `0x3790` is an owner/test byte used
by other commands (`/test`), not by the reload gate.

Classifier complication, `Pebble.exe:0x1400693e6`: `e8 95 a3 17 01` = `call 0x1411e3780`;
then `Pebble.exe:0x1400693f2`: `0f 84 80 00 00 00` = `je 0x140069478` when `al == 0`. The
length-7 arm of the classifier, `Pebble.exe:0x1411e3a44`:

```
b8 2f 72 65 6c         mov eax, 0x6c65722f   ; "/rel"
33 01                  xor eax, [rcx]
ba 6c 6f 61 64         mov edx, 0x64616f6c   ; "load"
33 51 03               xor edx, [rcx+3]
09 d2                  or edx, eax
0f 95 c0               setne al
c3                     ret
```

`al = 0` **only** for the token `/reload`. `Pebble.exe:0x140069478` then does
`48 8d 15 64 a5 ed 01 41 b8 62 00 00 00` = `lea rdx,[0x141f439e3]; mov r8d,0x62` and calls the
printer; `Pebble.exe:0x141f439e3` is `That command is unavailable in the connected test realm.
/test returns you to your previous realm.`

Net routing: `/reload` is client-local (it is not in the two 23-name multiplayer arrays,
`.opencode-findings/command-inventory-1207.md:135-142`), the arm sits behind the
`.creative-test:` test-realm gate, but the classifier deliberately excludes `/reload` from
that state and prints the test-realm refusal. Whether the arm can ever be reached in 1207 (an
alternate entry into the bucket chain, or different classifier semantics) is **UNKNOWN** -
both readings are consistent with the bytes I verified.

## 5. Handler `0x140064f00`: in-progress gate and toasts

`Pebble.exe:0x140064f1c`:

```
83 b9 e0 6c 00 00 ff      cmp dword [rcx+0x6ce0], -1
74 12                     je 0x140064f30
48 8d 15 9f 15 ed 01      lea rdx, [0x141f364cb]
41 b8 18 00 00 00         mov r8d, 0x18
e9 a0 01 00 00            jmp 0x1400650d7
```

- `Pebble.exe:0x141f364cb` (24 bytes): `c2 a7 37 41 6c 72 65 61 64 79 20 72 65 62 75 69 6c 64
  69 6e 67 2e 2e 2e 00` = `§7Already rebuilding...` (0xC2 0xA7 is UTF-8 `§`).
- If the slot is `-1` the handler initialises local command state (`0x140064f37`:
  `48 c7 84 24 00 02 00 00 01 00 00 00 ...` writes 1/1/0 into a local struct) and later
  reaches the success toast:

`Pebble.exe:0x1400650cd`: `48 8d 15 b7 13 ed 01 41 b8 43 00 00 00` = `lea rdx,[0x141f36488];
mov r8d,0x43`, and `Pebble.exe:0x141f36488` (67 bytes):
`c2 a7 37 52 65 62 75 69 6c 64 69 6e 67 2e 2e 2e 20 6b 65 65 70 20 70 6c 61 79 69 6e 67 ...`
= `§7Rebuilding... keep playing, the new build opens when it's ready.` (len 0x43 confirmed by
the `r8d` immediate).

`client+0x6ce0` is a shared state slot: `cmp dword [...+0x6ce0],-1` appears in ten places
(`0x140011ea4`, `0x14001298d`, `0x140064f1e`, `0x14014f8c1`, `0x140255b41`, `0x1402c1ceb`,
`0x1409c6184`, `0x1409c6c83`, `0x14110c054`, `0x14110caf9`), several followed by
`lea rcx,[...+0x6ce0]; call ...`. The exact meaning/encoding of the values is **UNKNOWN**.

## 6. Worker thread and cargo machinery

`Pebble.exe:0x1400650a4`: `48 8d 8e e0 6c 00 00` (`lea rcx,[rsi+0x6ce0]`);
`4c 8b 74 24 58 48 8b 5c 24 60` (reload `r14`, `rbx` from stack);
`83 39 ff 74 05 e8 54 7a a2 00` (`cmp dword [rcx],-1; je +5; call 0x140e2cb0a`);
`4c 89 b6 e0 6c 00 00 48 89 9e e8 6c 00 00` (`mov [rsi+0x6ce0],r14; mov [rsi+0x6ce8],rbx`).
This is a handle-pair store consistent with a spawned thread (JoinHandle + ThreadId); the
called function `0x140e2cb0a` was not analysed.

Cargo-related strings in `.rdata`:

- `Pebble.exe:0x141f48e44`: `2f 2e 63 61 72 67 6f 2f 62 69 6e 2f 63 61 72 67 6f 00` =
  `/.cargo/bin/cargo`, immediately preceded by `48 4f 4d 45` = `HOME` (0x141f48e40 region).
  A search for the literal `$HOME` over the whole image finds **nothing** - the claim's
  `$HOME/.cargo/bin/cargo` is a reconstruction (likely `env::var("HOME") + "/.cargo/bin/cargo"`),
  not a literal.
- `Pebble.exe:0x141f48e9a`: `2d 2d 72 65 6c 65 61 73 65` = `--release`, inside the packed
  literal `.../Pebble Worlds/Stability--colornever--release` (so `--color never --release` are
  adjacent cargo arguments).
- `Pebble.exe:0x141f3481c`: `63 61 72 67 6f` = `cargo`, followed by
  `15` (a length byte) and `Pebble.exe:0x141f34822`: `63 6f 75 6c 64 20 6e 6f 74 20 72 75 6e
  20 63 61 72 67 6f 3a 20` = `could not run cargo: `.
- `Pebble.exe:0x141f94ee4`: `2d 2d 72 65 73 75 6d 65` = `--resume`, packed as
  `quit--resume` + `1f` + `could not start the new build: ` + `c0 01 0a 00` + `windowssrc/app.rs`.

`0x140a2b610` is a real function (`41 57 41 56 41 55 41 54 56 57 53 48 83 ec 60 ...`), but a
RIP-relative scan of `0x140a2b610..0x140a2b610+0x3000` for references to `0x141f48e44/45/50`,
`0x141f48e9a`, `0x141f94ee4` or the cargo error string found **none**. The claim that this
closure uses cargo and reopens with `--resume` is therefore **UNVERIFIED** (it may reach them
indirectly, or the closure may be something else).

## 7. Observable effects (as far as proven)

- With `client+0x6ce0 != -1`: chat toast `§7Already rebuilding...`, no rebuild.
- With `client+0x6ce0 == -1`: state initialised, a worker handle is stored at
  `client+0x6ce0`/`+0x6ce8`, toast `§7Rebuilding... keep playing, the new build opens when
  it's ready.` The eventual reopening of the new build (`--resume`) is **UNKNOWN** beyond the
  string evidence.

## 8. UNKNOWNs

- Reachability of the `/reload` arm given the classifier refusal in the only realm that
  passes `0x1411b0390` (section 4).
- The `rbx` result encoding `-2` pending / `-1` success: not found in `0x140064f00` (no
  `48 83 fb fe` / `48 83 fb ff` in the handler region); the real encoding of
  `client+0x6ce0` values is undecoded.
- Which function in `0x140a2b610`'s reachable graph runs cargo and passes `--resume`, and how
  the new build is started.
- The identity/semantics of the called function `0x140e2cb0a` and of the ten other
  `client+0x6ce0` consumers.
