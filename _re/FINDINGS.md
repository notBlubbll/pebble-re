# Pebble.exe — decompilation assessment

> The Ghidra project that backed this assessment (`_re/ghidra_proj`, build
> 2026121206) was deleted on 2026-12-21 because Binary Ninja is now the primary
> RE tool. The findings and addresses below stand on their own as notes; no
> database is needed to read them.

The findings and addresses below refer to the **previous** executable, SHA256
`5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`.
The previous binary is preserved locally under `_re/binaries/` by hash. The
current `Pebble.exe`, copied from installed build `2026121206`, has SHA256
`7749E10C25CD3F271E0388AF6E32D9B91C95DB97CBBCF4F077E4B72F370A7DCA`.
Do not apply old addresses to the current binary without revalidation.
Engine: custom Rust engine on wgpu 30.0.2 / winit 0.30.13 (see previous analysis).

## Verdict

- **Source-level decompilation: no.** Release build, fully stripped: no `_ZN`/`_R`
  mangled symbols, no `.debug_*` sections, no PDB. Ghidra/IDA can only produce
  `FUN_140xxxxxx` bodies from `.pdata` function records; Rust's monomorphised
  generics and closures make them low-fidelity.
- **Structural decompilation: yes, and it works well.** The binary embeds its
  whole content layer as plain text: WGSL shaders, JSON gameplay tables, asset
  paths, and every panic site's `src/...` path. That is recoverable almost
  verbatim and is where the game's logic actually lives.
- No public source repo for this game exists (checked GitHub + pebbleworlds.com).

## Recovered

| artifact | path | size |
|---|---|---|
| 6 WGSL shader modules — terrain vertex/leaf sway, terrain fragment (opaque/cutout/trans/crystal/glow/far), terrain+sky+portal+void_skin, plus 3 naga/wgpu internal modules | `_re/extracted/shader_*.wgsl` | 142 KB |
| gameplay data: 2 500 ore rows, 1 000 gear effects, 700 world rules, 300 terrain presets (all rows re-parsed as valid JSON) | `_re/extracted/embedded_tables.jsonl` | 698 KB |
| 790 source module names with panic-message context | `_re/extracted/source_modules.txt`, `_re/extracted/panic_anchors.txt` | 22 KB |
| shader file names referenced by the renderer (`common`, `post`, `sky`, `terrain`, `ui`, `void_skin`, `waterfx`) | `_re/extracted/shader_names.txt` | — |
| decompiled backend selection: env override, gpu.txt reader, directive parser, word→enum matcher, adapter init | `_re/decompiled/*.c` (1602 dump removed; regenerate) | 60 KB |

Shaders carry their own comments naming the source modules, e.g.
`// The Pebble Cape's wearer (tier_capes.rs mark_void): drawn all over as the
void's sky (void_skin.wgsl)` — so the renderer's design is readable directly.

## Method

1. Triage: PE headers, imports, version resource, entropy (6.4 → unpacked), strings.
2. `_re/extract.py` — cluster `@vertex/@fragment/@compute` anchors, dump printable
   windows; harvest `{"id":...}` and ore rows; build the module map.
3. `_re/anchors.py` — panic-location anchors with surrounding messages.
4. `_re/scripts/DumpRefs.java` — Ghidra headless: find `PEBBLE_GPU`, `gpu.txt`,
   backend-name table, decompile referencing functions.

Ghidra command (rerun):

```
$env:JAVA_HOME="$env:USERPROFILE\scoop\apps\temurin21-jdk\current"; $env:MAXMEM="8G"
& "$env:USERPROFILE\scoop\apps\ghidra\current\support\analyzeHeadless.bat" `
  ".\_re\ghidra_proj" Pebble -import ".\Pebble.exe" -processor "x86:LE:64:default" `
  -scriptPath ".\_re\scripts" -postScript DumpRefs.java -analysisTimeoutPerFile 1200
```

## Ghidra result

Run: Ghidra 12.2 headless, full analysis, `.pdata` gave real function bounds.
Script output: `_re/ghidra_out.txt`; extracted bodies (1602 dump removed; regenerate): `_re/decompiled/*.c`.
Ghidra itself confirmed no DWARF and no PDB.

Note: the literal `use vulkan` never appears in the binary — the parser matches the
word `use` and then the backend word separately, which is why a plain string
search for it fails.

Recovered graph:

- `0x140b0dfe0` `env_override_PEBBLE_GPU_WGPU_BACKEND` — `getenv("PEBBLE_GPU")`,
  else `getenv("WGPU_BACKEND")`, both through the word parser; `-1` when unset.
  So the documented `gpu.txt` is the fallback, environment wins.
- `0x140b0ea10` `gpu_txt_read` — builds `<config>/gpu.txt` and reads it.
- `0x140b0e270` `gpu_txt_parse_directives` — line splitter + directive `match`:
  `bad <backend>` (append to an exclusion vector, deduped),
  `use <backend>` (set primary), `trying <backend>` (writes the same primary
  slot, i.e. an accepted synonym), `build <int>` (parsed digit by digit).
  Unknown lines are skipped.
- `0x140ab7de0` `backend_word_to_enum` — the word matcher, a length-then-bytes
  `match`. Accepts: `dx`/`dx12`/`d3d12`/`directx` → 0, `vulkan` → 1,
  `metal` → 2, `gl`/`gles`/`opengl` → 3, `cpu`/`software`/`warp`/`fallback` → 4,
  anything else → `0xff`. (The `0x64783132`/`0x736f667477617265` immediates are
  `"dx12"`/`"software"` inlined; 90 live byte variables because LLVM turned the
  match into a jump table — Rust decompiled at its worst.)
- The enum's name table is at `0x213b2d0`, confirmed by reading it:
  `["dx12" 4, "vulkan" 6, "metal" 5, "gl" 2, "software" 8]` — index == value,
  which is exactly the `dx12vulkanmetalglsoftware` string in `.rdata`.
- `0x140f644c0` `adapter_and_device_init` — 750-line renderer bring-up:
  fills the adapter/device descriptors (`device_type` 0x10000, feature bits,
  limits `0xffff`, `1000000`), calls `request_adapter`, then walks the adapter
  list through the name-heuristic table (`llvmpipe`, `swiftshader`, `warp`,
  `apple m`, `intel uhd`, `nvidia geforce`, …) and logs
  `pebbleGPU device ready` on success.

Readability: these are usable. Type recovery is poor (`undefined8` soup,
`CONCAT44` for every 64-bit move), but control flow, string tables and enum
values are exact, so behaviour can be reimplemented from them.
