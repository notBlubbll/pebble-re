# Updater control, PEBBLE_HANDED_OFF and /api/latest failure handling

Target: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe`, build stamp
`2026121206`, 40,798,208 bytes, SHA256 `7749E10C25CD3F271E0388AF6E32D9B91C95DB97CBBCF4F077E4B72F370A7DCA`.
Image base `0x140000000`; addresses below are VAs.

**Requested build changed to 2026121205.** The 1205 executable lives inside
`C:\Users\User\AppData\Roaming\Pebble\updates\updates.7z` and was **not extracted** (the
archive and clients were left untouched). Everything below is therefore evidence from
**1206**, the previous build. **Applicability to 1205 is UNVERIFIED** - do not apply the
addresses to 1205 without re-running the analysis. The 1206 root binary has the same
hash as the installed 1206 client already documented in `auth-login-current.md:3-6`.

Method: read-only static analysis only. One headless Binary Ninja session on the local
1206 copy (`tools.bn.open(analyze:true)`), plus `objdump` disassembly and PE
section/`.pdata` parsing. No client, network, proxy, capture or user file was launched or
modified. Decompiled artifacts went only to `_re/decompiled/`.

---

## Executive summary

1. **There is no updater opt-out environment variable in 1206.** The complete
   `PEBBLE_*` string set in the binary contains no `PEBBLE_NO_UPDATE`,
   `PEBBLE_SKIP_UPDATE` or similar. The only update-related variable is
   `PEBBLE_HANDED_OFF`.
2. **`PEBBLE_HANDED_OFF` is an internal one-shot hand-off marker, not a documented
   option.** The updater sets it to `"1"` on the child process it launches, and the
   receiving process uses its presence to skip the startup "scan `updates\`, relaunch
   the newest build" step once. It does not disable the `/api/latest` check or the
   download.
3. **`/api/latest` accepts only HTTP 2xx.** 404 and 501 both take the same error branch
   and produce the string `website answered <status>`; the task then logs
   `Pebble update: <error>` and `update_failed` and stores state `5`. They are **not**
   interpreted as "no update available".
4. **The hard "would not start" gate is a separate branch** driven by a filesystem
   check under `<config>\updates\<offered build>`, not by the `/api/latest` status.
5. **`gpu.txt`'s `build <n>` pin is documented as a manual build override**
   (`docs/DISTRIBUTION.md:59-65`, `docs/BACKENDS.md:23`), but in 1206 the
   offered-vs-current comparison uses the embedded build constant, not `gpu.txt`; its
   actual consumer was not traced (UNVERIFIED).

---

## 1. `/api/latest` request and status branch

The updater is one large async poll function at `0x140B87190`-`0x140B883BF` (4,655
bytes). It is the only code that references `/api/latest`:

- Request build: `0x140b871d2` `lea r8,[rip+0x140de74] # 0x141f9504d`
  (`/api/latest`), `0x140b871e1` `mov r9d,0xb` (length 11), call `0x140b897f0`.
- Status extraction and range check (`0x140b87338`-`0x140b87349`):

  ```
  140b87338: 8b 84 24 d0 02 00 00  mov eax,DWORD PTR [rsp+0x2d0]
  140b8733f: 8d 88 38 ff ff ff     lea ecx,[rax-0xc8]
  140b87345: 66 83 f9 64           cmp cx,0x64
  140b87349: 0f 83 db 01 00 00     jae 0x140b8752a
  ```

  `(status - 200) < 100` unsigned (16-bit) is the only accepted range, i.e.
  **200-299**. 404 and 501 both fail this test and jump to `0x140b8752a`.
- Error branch `0x140b8752a`-`0x140b87560` formats the failure message:

  ```
  140b8752a: 66 89 84 24 00 02 00 00  mov WORD PTR [rsp+0x200],ax
  140b87549: 48 8d 15 08 db 40 01     lea rdx,[rip+0x140db08] # 0x141f95058
  140b87560: e8 7b 2c 2c 01           call 0x141e4a1e0
  ```

  The text at `0x141f95059` is `website answered ` (17 chars, the `0x11` length byte
  sits at `0x141f95058`, which is what the `lea` points at). The status code is the
  formatted argument. After formatting, the function returns the error string to its
  caller (`0x140b8757e` cleanup, return).
- Success path (`0x140b875af` onward) parses the JSON, looks up the `windows-x64`
  entry (key reference at `0x140b87649`), and compares the offered build with the
  running build:

  ```
  140b877ae: 8b 6e f8              mov ebp,DWORD PTR [rsi-0x8]   ; offered build
  140b877b1: e8 3a e4 ff ff        call 0x140b85bf0             ; current build
  140b877b6: 39 c5                 cmp ebp,eax
  140b877b8: 0f 86 7b 01 00 00     jbe 0x140b87939              ; offered <= current -> no update
  ```

  Only when `offered > current` does it log `update_offered`:

  ```
  140b877c6: 48 8d 0d 9f d8 40 01  lea rcx,[rip+0x140d89f] # 0x141f9506c
  140b877cd: ba 0e 00 00 00        mov edx,0xe
  140b877d5: e8 06 62 00 00        call 0x140b8d9e0
  ```

  `0x140b85bf0` parses the embedded build stamp: its HLIL calls
  `sub_140df2e90("2026121206", 0xa)` (stamp at `0x141f94f40`).

**404/501 conclusion (1206):** both are non-2xx, so both take the identical
`website answered <status>` error path. There is no special case for 404 (or any
other code) anywhere else in the function, and no second `/api/latest` reference in
the binary.

## 2. What the caller does with the error

The poll wrapper is `0x1409DF2C0`-`0x1409DF5A2`. It receives the updater result in
`[rsp+0x60]`; `-1` is the success/`Ok` niche, any other value is the error string:

```
1409df329: 48 83 7c 24 60 ff   cmp QWORD PTR [rsp+0x60],0xffffffffffffffff
1409df32f: 0f 94 44 24 3f      sete BYTE PTR [rsp+0x3f]
1409df334: 0f 84 86 00 00 00   je 0x1409df3c0
```

Error path (non `-1`):

```
1409df373: e8 c8 95 42 01      call 0x141e08940        ; eprintln("Pebble update: {}", err)
1409df38a: 48 8d 0d 9c f7 59 01 lea rcx,[rip+0x159f79c] # 0x141f7eb2d  ; "update_failed"
1409df391: ba 0d 00 00 00      mov edx,0xd
1409df396: e8 45 e6 1a 00      call 0x140b8d9e0        ; event/log
```

State is then stored in the shared updater struct: `0x1409df3f1`
`mov DWORD PTR [r14+0x18],r13d` with `r13d = 5` on error, and `0x1409df3f5`
`mov DWORD PTR [r14+0x1c],r12d` (build/status). On a successful download the state is
`4` and `update_downloaded` is logged (`0x1409df420` region).

State consumers found: the main-menu renderer that references `Update available`
(`0x141f2e46a`, xrefs `0x140288edf`/`0x140288f37`) reads the same shared state at
`arg1+0x6020` and special-cases only **3** (download progress) and **4**
(`Restart to update`, string `0x141f2f822`). It has no state-5 branch:

```
if (rax_17 == 3)  ...
if (rax_17 != 4)  ...
...
if (var_1c8.d != 4) ...
```

**UNVERIFIED:** whether any other consumer treats state `5` as fatal. The
`would not start` error from §3 is delivered through the same error channel and also
becomes state `5`, so a distinction between "check failed" and "hard gate" cannot be
proven statically from the poll code alone without dynamic testing.

## 3. The `would not start` gate is separate from `/api/latest`

Inside the same updater function, after `update_offered` and detail validation, the
client calls `0x140B883C0` and branches on its boolean result:

```
140b878db: e8 e0 0a 00 00     call 0x140b883c0
140b878e0: 84 c0               test al,al
140b878e2: 0f 84 e7 00 00 00   je 0x140b879cf        ; false -> proceed with update
140b878ff: 48 8d 15 ef d7 40 01 lea rdx,[rip+0x140d7ef] # 0x141f950f5
140b87916: e8 c5 28 2c 01     call 0x141e4a1e0        ; "build {}: would not start ..."
```

The text at `0x141f950f6` is
`build ?: would not start on this computer: waiting for a newer one`
(the `lea` points one byte before, at the `0x3f`/length byte `0x141f950f5`).

`0x140B883C0` builds `<config root>\updates\<decimal offered build>` (path join at
`0x140b88485`, build formatted via `0x141e4a1e0` with the `{}`-style descriptor at
`0x141f95028`) and calls the metadata helper `0x141deb3a0`, whose HLIL checks file
attribute bits:

```
sub_141e095b0(&var_60, arg1, arg2)      ; metadata
result.b = (var_10 & 0x20000000) == 0
result.b |= (var_14 & 0x400) == 0       ; reparse point
result.b &= (var_14.b & 0x10) == 0      ; directory
```

So the gate is true when that path exists and is a regular, non-directory,
non-reparse file - a state/corruption guard for the update tree, not an
`/api/latest` status check. (Interpretation of the exact bit meanings is inferred
from the constants; the control flow is exact.)

`gpu.txt` `build <n>`: the documentation says it is the manual build override and the
updater rewrites it (`docs/DISTRIBUTION.md:59-65`, `docs/BACKENDS.md:23`), and the
parser is `gpu_txt_parse_directives` (`0x140b0e270`, directive prefix `build ` at
`0x21346e8` file offset). In 1206, however, the build comparison quoted in §1 calls
`0x140b85bf0`, which parses the embedded stamp - not `gpu.txt`. The pin's real
consumer was not traced: **UNVERIFIED** whether pinning can suppress the update check.

## 4. `PEBBLE_HANDED_OFF` - what it actually is

- Key string: `0x141f94ffe`, length `0x11` (17). Value used when set: the byte `'1'`
  at `0x141f91400` (`data_141f91400` = `"1"` followed by unrelated text).
- **Set site** in `0x140B88550`-`0x140B886F2` (the function that launches the updated
  client):

  ```
  140b885b9: 48 8d 15 79 cb 40 01  lea rdx,[rip+0x140cb79] # 0x141f95139  ; "PEBBLE_ASSETS"
  140b885c0: 41 b8 0d 00 00 00     mov r8d,0xd
  140b885c9: e8 02 0e 27 01        call 0x141df93d0                ; Command::env_remove
  140b885d7: 48 8d 15 20 ca 40 01  lea rdx,[rip+0x140ca20] # 0x141f94ffe  ; "PEBBLE_HANDED_OFF"
  140b885e5: 41 b8 11 00 00 00     mov r8d,0x11
  140b885ee: e8 9d 0c 27 01        call 0x141df9290                ; Command::env("PEBBLE_HANDED_OFF","1")
  140b88600: e8 1b 7c 27 01        call 0x141e00220                ; spawn/status
  ```

  On spawn failure the function prints `Pebble update: could not open {program}: {error}`
  (`0x141f95146`). So the marker is set by the updater on the child it starts, and
  `PEBBLE_ASSETS` is removed from that child's environment.
- **Read sites** (BN xrefs to `0x141f94ffe`): `0x140b1db35` in the startup function
  `0x140B1DA50`-`0x140B2270E`, `0x140b86a73` in `0x140B86A60`-`0x140B8718D`, and the set
  site `0x140b885d7`. The startup read:

  ```
  140b1db35: 48 8d 15 c2 74 47 01  lea rdx,[rip+0x14774c2] # 0x141f94ffe
  140b1db44: 41 b8 11 00 00 00     mov r8d,0x11
  140b1db4a: e8 51 01 2f 01        call 0x141e0dca0     ; env read
  140b1db57: 48 83 fa ff           cmp rdx,0xffffffffffffffff
  140b1db5b: 74 1c                 je 0x140b1db79
  ```

  `-1` means "not present" (the same convention is documented for the
  `PEBBLE_GPU`/`WGPU_BACKEND` reader, `_re/FINDINGS.md:67-69`). In the `-1` branch the
  startup code scans `<config root>\updates` and, when an entry is found, calls
  `0x140B88550` (`0x140b1dda5`) - i.e. it relaunches into the newer build with the
  hand-off marker. When `PEBBLE_HANDED_OFF` is present, that scan/relaunch block is
  skipped and execution continues to the `update.lock` handling at `0x140b1deaa`.

This matches `docs/DISTRIBUTION.md:130-132`: "`PEBBLE_HANDED_OFF` and the `.failed`
suffix gate a one-shot hand-off so the next process does not re-report the same
crash." It is also reported as the telemetry field `handedOff` (`0x141f952db`,
telemetry function `0x1409E6B40`-`0x1409E7E2C`).

**Not an opt-out:** nothing in the updater branches on `PEBBLE_HANDED_OFF` to skip
`/api/latest` or the download; the only observed effect is the one-shot
startup-relaunch suppression. Setting it externally is undocumented and unsupported,
and its interaction with crash/hand-off bookkeeping is **UNVERIFIED** (no client was
launched to test it).

## 5. Other update-related mechanisms seen

- `update.lock`: `<config root>\updates\update.lock` (`0x141f94f90`, length 11),
  handled by `0x140B86530`-`0x140B86652`. The download step calls it at
  `0x140b87aa1`; on failure (`rax_29 == 1`) the updater returns an I/O error
  (`sub_140b16440`, `_re/decompiled/sub_140b87190__140b87190.c:267-273`). Holding the
  lock is likewise not a supported opt-out and produces the same failure state.
- No `PEBBLE_*` updater switch exists in the 1206 string set; `PEBBLE_HANDED_OFF` is
  the only update-related name.

## 6. Uncertainty / what was not verified

- 1205: not analyzed. The 1205 `Pebble.exe` is inside `updates.7z`; it was not
  extracted, so every address here is 1206-only.
- State `5` consumer: not fully traced. The menu renderer ignores it, but a fatal
  consumer elsewhere cannot be excluded statically (it shares the error channel with
  the `would not start` gate).
- `gpu.txt` `build` pin: parser location known, consumer not traced.
- `0x140B883C0` path semantics: control flow is exact; the meaning of the metadata
  attribute bits is inferred from `0x141deb3a0`'s HLIL.
- No dynamic test was run (by instruction), so all statements about what the client
  does at runtime are static interpretations of the branches above.

## 7. Evidence index

| Topic | Evidence |
|---|---|
| Build stamp 2026121206 | `0x141f94f40`, parsed by `0x140b85bf0` |
| `/api/latest` request | `0x140b871d2` (`lea r8, 0x141f9504d`), `0x140b871e1` (len 0xb) |
| Status range check | `0x140b87338`-`0x140b87349` |
| `website answered ` error | `0x140b8752a`-`0x140b87560`, format at `0x141f95058/59` |
| Offered vs current build | `0x140b877ae`-`0x140b877b8` |
| `update_offered` log | `0x140b877c6`-`0x140b877d5` (string `0x141f9506c`, len 0xe) |
| `would not start` gate | `0x140b878db`-`0x140b87916`, string `0x141f950f6` |
| Gate path check | `0x140B883C0`-`0x140B88550`, metadata helper `0x141deb3a0` |
| Updater error handling | `0x1409df329`, `0x1409df373`, `0x1409df396`, `0x1409df3f1` |
| `PEBBLE_HANDED_OFF` set | `0x140b885d7`-`0x140b885ee` (value `"1"` at `0x141f91400`) |
| `PEBBLE_ASSETS` removed | `0x140b885b9`-`0x140b885c9` |
| Launch updated client | `0x140b88600` (`0x141e00220`) |
| `PEBBLE_HANDED_OFF` reads | `0x140b1db35` (startup), `0x140b86a73` |
| Startup relaunch scan | `0x140B1DA50`, HLIL lines 65-178 of `_re/decompiled/sub_140b1da50__140b1da50.c`; launch call `0x140b1dda5` |
| `update.lock` | `0x140B86530`, string `0x141f94f90`, call `0x140b87aa1` |
| Docs cross-check | `docs/DISTRIBUTION.md:42-69,112-132`, `docs/BACKENDS.md:23`, `docs/SAVES.md:240-258` |
