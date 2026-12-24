# pebble-re documentation pass — done

## Delivered (committed as `4927be4`, docs + README only, no push)

- `docs/DISTRIBUTION.md` — packaging (unsigned, no manifest, version resource
  `Pebble 0.1.0`, build stamp `2026121203` @ `0x21336440`), the self-updater
  (`/api/latest` → `.zip.part` → verify → `%SystemRoot%\System32\tar.exe -xf` →
  relaunch from `%APPDATA%\Pebble\updates\<build>\Pebble\`), the `gpu.txt`
  `use`/`bad`/`trying`/`build` directives and the build gate, device-code login
  (`/api/device/start`, `/api/device/poll`, `/activate?code=`, `/api/game-login`,
  `install-id`, `pb_`), telemetry (`/api/game-start|crash|report`, `install`,
  `build`, `windows-x64`, `events`, `pebble-reports`, crash banner, `crash-sent.txt`),
  the Ko-fi shop funnel (`shop-items.json` embedded @ `0x1f2997d`) and
  `assets/shared-server.json` + env overrides.
- `docs/RENDERER.md` — all six recovered modules with offsets/entrypoints, terrain
  vertex motion sources (flower/leaf sway, coral, cobweb, wave, chop shake), the
  six `fs_*` variants, void skin/water/sky/ui/shaft/post, the ≤3 group / ≤6 binding
  layout, `texture_2d_array` + `textureLoad(layer)` conventions, naga runtime
  compilation, backend split.
- `docs/ENGINE.md` — stack table (wgpu 30.0.2, winit 0.30.13, glam, image
  0.25.10, rodio 0.23.0, symphonia, native-tls/SChannel), the 790-path module map
  grouped by area, the client/server split from the captured handshake, unknowns.
- `README.md` — new `## Docs` section linking the three files.

## Evidence used

- Binary: version resource + `Get-AuthenticodeSignature` → `NotSigned`; absence of
  `manifest`/`assemblyIdentity`/`requestedExecutionLevel`/`Common-Controls` strings;
  raw `&str` slices for `gpu.txt` @ `0x2135c20` and `build `/`use `/`bad `/`trying `
  @ `0x21346e8`; updater block @ `0x21364f0`; telemetry block @ `0x20fd551`;
  auth block @ `0x2136200`; path pieces @ `0x2136489`; `shared-server.json`
  @ `0x21342b1`; embedded `shop-items.json` @ `0x1f2997d`.
- Repo: `_re/extracted/{shaders_manifest.json,shader_*.wgsl,shader_names.txt,source_modules.txt}`,
  `_re/decompiled/gpu_txt_read__140b0ea10.c`, `_re/FINDINGS.md`, `PROTOCOL.md`,
  `README.md`.

## Deviations

- Binary Ninja headless would not start (`bn.open` → "server did not start"); all
  binary evidence was taken with direct PE reads in PowerShell instead (VA→file
  offset via the section table). No Ghidra re-run.
- The `.rsrc` type-directory walk produced garbage (bogus `n`), so the "no manifest"
  claim rests on string absence plus `README.md:7`, not on a resource enumeration —
  marked as such in the doc.
- `docs/DISTRIBUTION.md` was amended once to correct a slice offset
  (`0x21346f0` → `0x21346e8`) before the commit landed; commit is clean.
