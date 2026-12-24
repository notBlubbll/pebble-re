# Conditional player coordinate wrap in Pebble 2026121207

Target: installed build SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`; image base `0x140000000`. Findings are from static disassembly and bounded execution of the isolated routine with synthetic state, not from a running game, server, save, capture, or network test. `_re/test_world_wrap.py` contains the hash-pinned fixture and six passing regression tests. This finding supplements `.opencode-findings/world-size-wrap-review-1207.md`: that review correctly said the *rendering* transform alone does not prove player wrapping; the separate routine found afterward does demonstrate conditional coordinate adjustment.

## Evidence

- One direct caller passes the client pointer: `0x14023c307: mov rcx, rbx`; `0x14023c30a: call 0x1401cddc0`. A scan of the 1207 `.text` for relative direct calls found this single candidate; no exclusive-callers assertion is made about indirect calls.
- The called routine gates on exact flag equality: `0x1401cddc3: cmp byte ptr [rcx + 0x957f], 1`; `0x1401cddca: jne 0x1401ce124`. It derives `L` from the size: `0x1401cddd0: mov edi, dword ptr [rcx + 0x9564]`; `0x1401cddd6: shl edi, 4`; `0x1401cddd9: cvtsi2ss xmm0, edi`.
- The routine loads `Client+0xe628` (X) at `0x1401cddf8` and `Client+0xe630` (Z) at `0x1401cdde8`. The separate coordinate-teleport routine in the earlier review stores the player's X/Z to those fields. At `0x1401cde26`–`0x1401cde54`, X < 0 adds L; X >= L subtracts L; an in-range X is unchanged. It writes the adjusted X to `Client+0xe628` (alternate empty-array path at `0x1401cdf8f`–`0x1401cdfae`).
- `0x1401cdf83`–`0x1401cdfef` performs the analogous Z adjustment and stores it at `Client+0xe630` (alternate empty-array path `0x1401cdfc8`–`0x1401ce138`). Only one add/subtract of L occurs on each axis per call, so arbitrary out-of-range inputs are not necessarily normalized in one call. This is not a general `% L` routine. The inspected routine does not write the Y field.
- Additional fields at `Client+0xe634`, `Client+0xe63c`, `Client+0x956c`, and `Client+0x9574` are shifted consistently; the loop shifts pairs of float fields at `+0x30/+0x3c` (X) and `+0x38/+0x44` (Z) in each `0x88`-byte record pointed to by `Client+0x7788` with count at `+0x7790`. Their exact gameplay identities and network meaning are not asserted.
- From the earlier review, the specific environment-selected streamed layout sets `S=156` and the relevant flag, with a caller copying the generated object into this client structure. For that path `L = 156*16 = 2496`. This does not show that the network value `home_size: streamed` activates that layout or that all worlds wrap.

## Isolated checks

`python -m unittest _re.test_world_wrap -v`: six tests passed with the installed build and optional Unicorn emulator. Fixtures cover negative, zero, interior and exact upper boundaries; flags 0, 1 and 2; `S=1` and `S=156`; record counts 0, 1, 2, 3, 4, 5 and 8; a displacement larger than one period; preservation of the synthetic Y field; and failure on an unpinned executable. One sample: flag 1, S=156, X=-0.5, Z=2496.5 produces X=2495.5, Z=0.5 in one routine call. With flag 0 or 2, the fixture remains unchanged. Synthetic record fields receive matching X/Z shifts.

## Limits

This proves a conditional client coordinate-adjustment path, not a completed walk around a live world. It does not show all settings that activate the flag, whether ordinary online/home worlds enable it, seam continuity for generated terrain, collision, entities, block edits or network synchronization, or the build-height limit. The player's rendering-image adjustment at `0x140004abd`–`0x140004b48` remains a separate mechanism.
