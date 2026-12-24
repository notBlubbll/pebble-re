# Pebble engine provenance vs Rustcraft

Date: 2026-12-14. Scope: read-only. Local target `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`
(tracked docs + extracted module/panic anchors); public sources via web search and GitHub's
public API/raw files. No binary decompilation, no captures, no live clients, no files outside
`.opencode-findings/` touched.

## Executive summary

- **NO MATCH. Pebble (pebbleworlds.com, "Pebble Worlds") is not based on
  https://github.com/rustcraft-dev/rustcraft.** The two games do not share an engine, a crate
  layout, a renderer architecture, a network stack, a save format or a build toolchain. The
  only overlaps are generic Rust ecosystem crates (wgpu/winit/serde/image/rodio/flate2/base64),
  which are exactly the kind of coincidence the brief warns about.
- The other public project also called "rustcraft" (`dskart/rustcraft`) is ruled out too: it is
  a 2021 wgpu-0.7/winit-0.24 sandbox with no multiplayer, last pushed 2021-06-02
  (https://api.github.com/repos/dskart/rustcraft, `"created_at":"2021-05-04T23:01:42Z"`,
  `"pushed_at":"2021-06-02T01:29:30Z"`).
- **Baseline established from the binary itself:** Pebble is a bespoke, single-crate Rust engine
  over wgpu 30.0.2 + winit 0.30.13 with no ECS, a TCP/JSON protocol and native-tls/SChannel. The
  only code-level "bases" that can be named are those third-party crates.
- **Base project beyond that: INCONCLUSIVE.** No public project matching Pebble's distinctive
  module names was found. Pebble has no public source repo (`_re/FINDINGS.md:21`), the
  pebbleworlds.com forum content could not be read (JS-rendered), and grep.app code search was
  rate-limited (HTTP 429) in this session, so a public leak under another name cannot be excluded.

## 1. Facts checked on the Rustcraft side (rustcraft-dev/rustcraft)

Repository: https://github.com/rustcraft-dev/rustcraft. Public, MIT-licensed Rust voxel sandbox
by an organisation, not a solo handle. GitHub API (https://api.github.com/repos/rustcraft-dev/rustcraft):
`"created_at":"2024-09-18T09:29:01Z"`, `"language":"Rust"`, topics
`["bevy","bevy-engine","game","minecraft-clone","rust-lang"]`, `"forks_count":25`.

- README (https://raw.githubusercontent.com/rustcraft-dev/rustcraft/main/README.md):
  > "A voxel sandbox with survival, an underworld to go down into, and mini-games on its official
  > server. Written in Rust with [Bevy](https://bevy.org)."
- Root Cargo.toml (https://raw.githubusercontent.com/rustcraft-dev/rustcraft/main/Cargo.toml), a
  workspace of `shared`, `client`, `server`, `crates/protocol`, `crates/codex`, `crates/game`,
  `crates/rc_audio`, `crates/rc_core`, `crates/rc_modhost`, `crates/rc_perf`,
  `crates/rc_telemetry`, `crates/web`, `crates/android`, `tools/xtask`, with:
  > `bevy = { version = "=0.19.1", default-features = false }`
  > `wgpu = { version = "29", default-features = false }`
  > `winit = { version = "0.30", default-features = false }`
  and `bevy_renet = "5.0"`, `rapier3d = "0.36"`, `lz4 = "1.28.1"`, `postcard = { version = "1" ... }`.
- ARCHITECTURE.md (https://raw.githubusercontent.com/rustcraft-dev/rustcraft/main/ARCHITECTURE.md):
  > "Solo and multiplayer run the same code: in Singleplayer the game's binary starts the server in
  > a thread of its own process and the client talks to it over UDP on the loopback interface."
  and
  > "The server ticks at 20 Hz; its loop turns every 4 ms so the transport never waits for a tick."
  It also describes `.ron` content data, WASM mods via wasmtime, per-region chunk files, and
  `hub/` (axum + Postgres) for accounts/realms.
- rust-toolchain.toml (https://raw.githubusercontent.com/rustcraft-dev/rustcraft/main/rust-toolchain.toml):
  > `channel = "nightly-2026-10-01"`
- The project's early history is a Bevy Minecraft clone from Sep 2024 (e.g. commit
  "Use Bevy logging system" 2024-11-18, "feat: rename project" 2024-12-03 in
  https://api.github.com/repos/rustcraft-dev/rustcraft/commits). Its RustCraft v0.28 release is
  dated 12 December 2026 on https://rustcraft.dev/ ("Latest version Rustcraft 0.28 12 December 2026").

## 2. Facts checked on the Pebble side

Local docs and extracted anchors (all paths under the repo root):

- Engine summary, `README.md:48-50`:
  > "Not Bevy/Unity/Godot/Unreal. A custom in-house Rust engine over **wgpu 30.0.2**"
  > "(`wgpu-core`, `wgpu-hal`, `naga`) with **winit 0.30.13**, `glow`/`glutin_wgl_sys` for"
  > "GL, `glam`, `image`, `fontdue`, `rodio`/`cpal`/`symphonia`, `ureq`/`native-tls`"
- Architecture, `docs/ENGINE.md:3-5`:
  > "Pebble runs on a custom in-house Rust engine. It is not Bevy, Unity, Godot or"
  > "Unreal: there is no ECS framework, no editor and no asset pipeline crate — the"
  > "engine, the game and the content live in one `pebble` crate and one binary."
- Pinned crate versions, `docs/ENGINE.md:20-22`:
  > "Registry paths in the binary pin three versions exactly —"
  > "`image-0.25.10`, `rodio-0.23.0`, `base64-0.23.1`"
  > "(`/Users/gam0295/.cargo/registry/src/index.crates.io-*/…`)"
- Build provenance, `README.md:11-12`:
  > "- Toolchain: Rust, `x86_64-pc-windows-gnu`, rustc commit `20ddd017…` (2026-11-25),"
  > "  cross-compiled from `/tmp/pebble-public-2026121203` on a `/Users/gam0295` host"
  Confirmed in the anchors, `_re/extracted/panic_anchors.txt:113`:
  > "/rustc/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/librar"
- Engine verdict already recorded, `_re/FINDINGS.md:9`:
  > "Engine: custom Rust engine on wgpu 30.0.2 / winit 0.30.13 (see previous analysis)."
  and `_re/FINDINGS.md:21`:
  > "- No public source repo for this game exists (checked GitHub + pebbleworlds.com)."
- Renderer, `docs/RENDERER.md:3`:
  > "The renderer is a hand-written wgpu pipeline. Every module below was recovered"
  with third-party shaders identified as such, `docs/RENDERER.md:19-20`:
  > "`shader_00` through `shader_02` are the game's own; `shader_03`–`shader_05` are"
  > "wgpu internals that happen to be linked in verbatim"
- First-party module mass, `_re/extracted/source_modules.txt:784-786`:
  > "  13  src/world.rs"
  > "  11  src/world/streamed.rs"
  > "   1  src/worldgen.rs"
  plus game modules such as `src/terrain.rs` (:691), `src/mesher.rs` (:489),
  `src/mesher/leaf_canopy.rs` (:490), `src/dims/*` (:238-252), `src/dungeon/*` (:258-270),
  `src/multiplayer/*` (:504-546), `src/portalwand/*` (:594-598).
- **No Bevy anywhere in the extracted module set.** `grep -i bevy` over
  `_re/extracted/source_modules.txt` (790 module paths) and `_re/extracted/panic_anchors.txt`
  returns no matches. The only `wgpu` module path is `src/backend/wgpu_core.rs`
  (`source_modules.txt:88`), i.e. a wgpu internal, not a Pebble crate name.
- **No "rustcraft" string anywhere in the repo** (`grep rustcraft` over the whole working tree:
  no matches).
- Site: https://pebbleworlds.com does not state an engine ("Build a home, draw a portal, and see
  what's on the other side."). A forum thread asks the question without a readable answer:
  https://pebbleworlds.com/forum?thread=f7f2e9837c41ec570bcce7241479d796
  ("What's the game engine used? Will it be on steam?") and
  https://pebbleworlds.com/forum?thread=1496291aab1a18dc4620e24de5ae329b
  ("is this game source-available or if this is gonna be posted anywhere like github").

## 3. Fingerprint comparison

| dimension | Pebble (local evidence) | Rustcraft (public evidence) | verdict |
|---|---|---|---|
| Engine foundation | hand-written engine, no ECS (`docs/ENGINE.md:3-5`) | Bevy 0.19.1 (`Cargo.toml`; README) | different |
| Graphics | wgpu 30.0.2, naga WGSL compiled at runtime, GL fallback via glow/glutin (`README.md:48-50`, `docs/RENDERER.md:154-162`) | wgpu 29 through Bevy's renderer (`Cargo.toml`) | different major, different layer |
| Windowing | winit 0.30.13 used directly (`README.md:49`, `panic_anchors.txt:590`) | winit 0.30 via `bevy_winit` (`Cargo.toml`) | same winit band (Bevy 0.19 uses it) - coincidence |
| Crate layout | one `pebble` crate + one binary (`docs/ENGINE.md:3-5`) | workspace: shared/client/server/protocol/codex/... (`Cargo.toml`; ARCHITECTURE.md) | different |
| Game modules | `world`, `world/streamed`, `terrain`, `mesher`, `dims`, `dungeon`, `portalwand`, `villages`, `structures`, `multiplayer/realms`, `field_atlas` (`source_modules.txt:238-270, 489-490, 691-694, 756-757, 784-786`) | shared/client/server + `crates/*` with Bevy systems; no matching names seen in ARCHITECTURE.md | no shared fingerprint |
| Networking | TCP, 4-byte big-endian length prefix, JSON serde enums, TLS via native-tls/SChannel (`docs/ENGINE.md:16-18`; `panic_anchors.txt:746` schannel-0.1.30) | bevy_renet/netcode over UDP, bincode (`Cargo.toml`; ARCHITECTURE.md "UDP on the loopback interface") | different |
| World/save model | server owns edit overlay, `revision`, `world.bin.gz`, per-feature JSON (`docs/WORLD.md:87-105`, `:342-357`) | server-authoritative world, per-region chunk files (`region_of`, `region_file_name` in server lib.rs) | different |
| Content model | embedded JSON tables + WGSL text + custom content (`docs/WORLD.md:109-118`, `_re/FINDINGS.md:25-31`) | `.ron` content files, WASM mods (ARCHITECTURE.md) | different |
| Toolchain/host | rustc 20ddd017 (2026-11-25), `x86_64-pc-windows-gnu`, built on macOS `/Users/gam0295` (`README.md:11-12`) | `nightly-2026-10-01`, multi-platform CI (rust-toolchain.toml) | different |
| Dates | build stamps `2026121203`-`2026121207` (Dec 2026) | v0.28 released 2026-12-12 | same day - coincidence |

## 4. Common crates vs direct reuse

Shared names are all generic ecosystem crates, present in thousands of Rust projects, and none
is pinned to the same version/feature set on both sides:

- `wgpu`/`naga`: Pebble 30.0.2 (direct, `wgpu-hal`/`wgpu-core` trees linked in verbatim,
  `docs/ENGINE.md:62-66`); Rustcraft 29 (via Bevy). Different major.
- `winit 0.30`: both, because Bevy 0.19 also uses winit 0.30.
- `image 0.25`, `serde`, `flate2`, `base64`, `rodio` (Bevy audio uses rodio), `ureq` (Rustcraft
  client uses it with rustls; Pebble with native-tls).
- No shared project-specific string, module name, shader header, protocol verb, save-file name
  or crate name was found between the two code bases.

Caveat on the module map: some paths grouped as "engine plumbing" in `docs/ENGINE.md:58-61`
(`arena/*`, `pool`, `command/*`, `pipeline_cache`, `binding_model`, `lock/ranked.rs`,
`raw_rwlock.rs`) coincide with wgpu-core's own source layout and are most likely wgpu internals,
not Pebble gameplay code. That is another example of wgpu-crate coincidence to keep out of any
provenance claim.

## 5. Base-project assessment

- **Ruled out with evidence:** `rustcraft-dev/rustcraft` (Bevy, workspace, UDP, MIT, different
  stack) and `dskart/rustcraft` (2021 wgpu 0.7 demo, `winit = "0.24"` in its Cargo.toml).
- **Not supported:** Bevy, Unity, Godot, Unreal (`docs/ENGINE.md:3-5`, `README.md:48`).
- **What can be named as code-level bases:** wgpu 30.0.2 (+ naga/wgpu-core/wgpu-hal),
  winit 0.30.13, rodio 0.23.0/cpal/symphonia, fontdue 0.9.5, image 0.25.10/png 0.18.1/flate2,
  hyper/http/ureq 3.6.0/native-tls/schannel, serde/serde_json, glam 0.34.3, base64 0.23.1,
  bytemuck, smol_str, fastrand, hashbrown, arboard, num-rational, ash 0.38. Every version is
  pinned by registry paths in `_re/extracted/panic_anchors.txt` and `_re/extracted/shader_04`,
  so these are verified links, not guesses.
- **Inconclusive:** whether Pebble's game layer was seeded from some private/tutorial code base
  that never leaked publicly. No public match was found, and the absence of a public source repo
  (`_re/FINDINGS.md:21`) means the only definitive evidence would be the author's own statement
  or the source tree.

## 6. Unverified / open

- `unverified: pebbleworlds.com forum thread contents` - the forum is JS-rendered; fetching the
  pages (`format=text|markdown` variants too) returns only the shell, so any developer statement
  about the engine in those threads could not be read.
- `unverified: public code search for Pebble module names` - grep.app returned HTTP 429 for
  `leaf_canopy`, `portalwand`, `field_atlas`, `PEBBLE_GPU`, `pebbleGPU`, `pebbleworlds`,
  `rustcraft`; GitHub code search needs authentication (401). A public leak under another name
  is therefore not excluded.
- `unverified: author identity` - the only handles are the private build user `gam0295`, the
  forum handle "pebble", and Ko-fi `pebblegamer` (`docs/DISTRIBUTION.md:105`); nothing public
  ties them to Rustcraft's contributors.
- The binary is stripped and the two projects have different isa/hosts; this analysis compares
  structure and fingerprints, not a source diff. If Pebble's source ever becomes available, a
  direct diff is the decisive test.
