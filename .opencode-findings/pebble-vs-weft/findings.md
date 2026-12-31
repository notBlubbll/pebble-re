# Is Pebble (build 2301) based on / built with Weft?

**Verdict: NO.** Pebble's client is not built on Weft. Weft is a separate Rust voxel-sandbox game engine (MPL-2.0, by VortexSo4, version 26.12.2); its crates are `weft`, `weft_abi`, `weft_sdk`, `weft_noise`, `weft_render`, `weft_engine`, `weft_vulkan`, `weft_wgpu`, `weft_android`. None of them, nor any crate paved by them (tokio, iroh, kira, reqwest, rustls, parry3d-f64, rayon, mimalloc, lz4_flex, zip, ...), appears in Pebble 2301's compiled crate list, and the string `weft` never appears as a crate path in the binary or the source map. The only overlap is generic Rust graphics/ecosystem crates that both engines picked independently (wgpu 30.x, winit 0.30.13, glam 0.34.x, ash 0.38, bytemuck, png, arboard, serde, gpu-allocator). Both are Rust voxel games over wgpu, i.e. the same genre and the same generic stack, not one built on the other.

The question also hypothesized Weft might be a web framework (axum/leptos/...). It is **not**: Weft is a Minecraft-like voxel sandbox engine with its own GUI, mods and renderer, and its dependency set contains no axum/leptos/trunk/dioxus.

---

## (a) What Weft is

Source: https://github.com/Weft-Rust/Weft (default branch `master`; GitHub API: license MPL-2.0, 420 stars, created 2026-10-29, pushed 2026-12-20).

`README.md` (verbatim, fetched from `raw.githubusercontent.com/Weft-Rust/Weft/master/README.md`):

> `Weft is a voxel sandbox engine written in Rust. The game itself is a mod, `mods/base`, built only on the public SDK: it has no private hooks into the engine, so anything it does, another mod can do or change. Weft is not a Minecraft clone and does not read Minecraft worlds; it plays like one and borrows its numbers where that makes sense.`

> `> Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft. Weft contains no Minecraft code or assets.`

> `Requires Rust 1.95 or newer.`

> `## Project status` / `Early. The mod interface and the save format can still change between versions. A mod built against another engine version refuses to load and asks to be rebuilt rather than crashing.`

> `Made by [VortexSo4](https://github.com/VortexSo4).`

Other README facts: world made of cubic 16x16x16 chunks, GPU terrain generation, deterministic worldgen with caves/dimensions/biomes; parallel region ticking; RGB block light; Blockbench models; resource/shader packs; P2P multiplayer ("Open to Friends" ticket); native C-ABI mods loaded from zip files; runs on Windows/Linux/macOS/Android; the app binary is `weft` (Windows data dirs `%APPDATA%\Weft`).

### Weft's workspace Cargo.toml (`[workspace.dependencies]`, verbatim)

`version = "26.12.2"`, `edition = "2024"`, `license = "MPL-2.0"`, `rust-version = "1.95"`, `members = ["crates/*", "backends/*", "mods/*", "mods/base/api"]`.

Internal crates:

```
weft_abi = { path = "crates/abi" }
weft_sdk = { path = "crates/sdk" }
weft_noise = { path = "crates/noise" }
weft_render = { path = "crates/render" }
weft_engine = { path = "crates/engine" }
weft_vulkan = { path = "backends/vulkan" }
weft_wgpu = { path = "backends/wgpu" }
base_api = { path = "mods/base/api" }
```

External dependencies (verbatim lines):

```
ash = "0.38"
ash-window = "0.13"
wgpu = { version = "30", default-features = false, features = ["std", "parking_lot", "vulkan", "metal", "dx12", "naga-ir"] }
pollster = "0.4"
gpu-allocator = { version = "0.28", default-features = false, features = ["vulkan", "std"] }
winit = "0.30"
raw-window-handle = "0.6"
naga = { version = "30", features = ["wgsl-in", "spv-out"] }
glam = { version = "0.34", features = ["bytemuck", "mint-05"] }
bytemuck = { version = "1", features = ["derive"] }
log = { version = "0.4", features = ["std"] }
rayon = "1"
parking_lot = "0.13"
crossbeam-channel = "0.5"
libc = "0.2"
libloading = "0.9"
lz4_flex = "0.14"
png = "0.18"
rustc-hash = "2"
arboard = { version = "3", default-features = false, features = ["wayland-data-control"] }
iroh = "1"
tokio = { version = "1", features = ["rt-multi-thread", "macros", "sync", "time", "net", "io-util"] }
zip = { version = "2", default-features = false, features = ["deflate"] }
kira = { version = "0.12.5", default-features = false, features = ["cpal", "wav", "pcm", "ogg", "vorbis", "mp3", "flac"] }
serde = { version = "1", features = ["derive"] }
serde_json = "1"
# The mod catalog's downloads: certificates of its own, as a phone has none for Rust to read.
reqwest = { version = "0.13", default-features = false, features = ["rustls-no-provider", "blocking"] }
rustls = { version = "0.23", default-features = false, features = ["ring", "std"] }
webpki-roots = "1"
sha2 = "0.11"
mimalloc = { version = "0.1", default-features = false }
```

`crates/engine/Cargo.toml` adds `parry3d-f64 = "0.31.1"`, `syn = "2"`, `quote = "1"`, `proc-macro2 = "1"`, `jni = "0.22.4"` (Android). `Cargo.lock` has 556 packages; resolved versions of interest: ash 0.38.0+1.3.281, wgpu 30.0.1, naga 30.0.1, winit 0.30.13, glam 0.34.1, tokio 1.54.1, iroh 1.4.1, kira 0.12.5, reqwest 0.13.5, rustls 0.23.46, sha2 0.11.1, parry3d-f64 0.31.1, mimalloc 0.1.52, hyper 1.12.0 (transitive), tower 0.5.3 (transitive), http 1.5.0 (transitive), wasm-bindgen 0.2.129 (transitive), web-sys 0.3.106 (transitive). No axum, leptos, leptos_axum, trunk, dioxus, actix-web, rocket, warp, diesel, sqlx, yew, sycamore anywhere in the lock.

## (b) Pebble's third-party crate list (build 2301, from the panic-location source map)

Source: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\rust_source_map_2301.json` (`crates` array; binary `Pebble.exe` SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`). Stats: `source_files=1084`, `crate_files=600`, `first_party_files=359`, `std_files=125`, `unique_panic_sites=11216`; rustc commit `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf`.

**95 distinct third-party crates** (sorted, verbatim from the map):

```
addr2line-0.27.1, arboard-3.7.0, arrayvec-0.7.9, ash-0.38.0+1.3.281, base64-0.23.1, base64ct-1.8.3, bit-set-0.10.0, bit-vec-0.9.1, block-buffer-0.10.4, bytemuck-1.25.2, bytes-1.12.2, chacha20-0.10.2, clipboard-win-5.5.0, codespan-reporting-0.13.1, cpal-0.18.2, der-0.8.3, dpi-0.1.2, encoding_rs-0.8.44, fastrand-2.5.0, fdeflate-0.3.7, flate2-1.1.11, foldhash-0.1.5, fontdue-0.9.5, generic-array-0.14.7, gimli-0.34.0, glam-0.34.3, glow-0.17.0, gpu-allocator-0.28.0, half-2.7.1, hashbrown-0.15.5, hashbrown-0.16.1, hashbrown-0.17.1, hashbrown-0.17.2, http-1.6.0, httparse-1.10.1, image-0.25.10, indexmap-2.14.2, lazy_static-1.5.1, libloading-0.8.9, libm-0.2.16, log-0.4.35, memchr-2.8.3, miniz_oxide-0.9.1, moxcms-0.8.1, naga-30.0.2, naga-types-30.0.2, native-tls-0.2.18, num-rational-0.4.2, once_cell-1.21.4, parking_lot-0.12.5, parking_lot_core-0.9.12, pem-rfc7468-1.0.0, percent-encoding-2.3.2, png-0.18.1, pxfm-0.1.30, rand-0.10.4, range-alloc-0.1.5, rodio-0.23.0, rustc-demangle-0.1.28, rustls-pki-types-1.16.0, schannel-0.1.30, serde-1.0.229, serde_core-1.0.229, serde_json-1.0.154, sha2-0.10.9, simdutf8-0.1.5, smallvec-1.16.6, smol_str-0.2.2, symphonia-bundle-flac-0.5.5, symphonia-bundle-mp3-0.5.5, symphonia-codec-aac-0.5.5, symphonia-codec-pcm-0.5.5, symphonia-codec-vorbis-0.5.5, symphonia-core-0.5.5, symphonia-format-isomp4-0.5.5, symphonia-format-ogg-0.5.5, symphonia-format-riff-0.5.5, symphonia-metadata-0.5.5, symphonia-utils-xiph-0.5.5, tracing-core-0.1.36, ttf-parser-0.25.1, unicode-segmentation-1.13.3, unicode-width-0.2.3, ureq-3.6.0, ureq-proto-0.7.2, utf8-zero-0.8.1, wgpu-30.0.2, wgpu-core-30.0.2, wgpu-hal-30.0.2, wgpu-types-30.0.2, windows-0.62.2, windows-core-0.62.2, windows-result-0.4.1, windows-strings-0.5.1, winit-0.30.13
```

(The list above is the 95 entries of the map's `crates` array; reproduced by `%LOCALAPPDATA%\Temp\opencode\user-launch\weft_check.py`.)

Notable crates: wgpu/wgpu-core/wgpu-hal/wgpu-types 30.0.2 + naga/naga-types 30.0.2; ash 0.38.0+1.3.281; winit 0.30.13; glow 0.17.0; glam 0.34.3; image 0.25.10; fontdue 0.9.5/ttf-parser; rodio 0.23.0 + cpal 0.18.2 + symphonia 0.5.5 (AAC/FLAC/Vorbis/MP3); ureq 3.6.0 + ureq-proto 0.7.2 + http 1.6.0 + httparse 1.10.1 + native-tls 0.2.18/schannel 0.1.30; serde/serde_json 1.0.229/1.0.154; arboard 3.7.0; base64 0.23.1; windows 0.62.2.

Notes on the list:
- The `crates` array reports `weft`/`weft_*`: **none** (`crate names containing weft: []`).
- Regex `index\.crates\.io-[0-9a-f]+/([A-Za-z0-9_]+)-([0-9][^/]*)` over the raw JSON text finds 53 unique crate-version strings, a subset: many crate paths in the map use other registry prefixes (`/cargo/registry/25cdd57fae9f0462/...`, `/cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/...`) so the `crates` array (95) is the authoritative set.
- Raw source map text contains `"weft"` (case-insensitive): **False**.

## (c) Weft's core crates vs Pebble 2301

| crate | Weft (Cargo.lock) | Pebble 2301 (source map) |
|---|---|---|
| **weft** (app) | 26.12.2 | ABSENT |
| **weft_abi / weft_sdk / weft_noise / weft_render / weft_engine / weft_vulkan / weft_wgpu** | 26.12.2 | ABSENT |
| ash | 0.38.0+1.3.281 | PRESENT ash-0.38.0+1.3.281 (same) |
| ash-window | 0.13.0 | ABSENT |
| wgpu | 30.0.1 | PRESENT wgpu-30.0.2 (different patch) |
| pollster | 0.4.0 | ABSENT |
| gpu-allocator | 0.28.0 | PRESENT gpu-allocator-0.28.0 (same) |
| winit | 0.30.13 | PRESENT winit-0.30.13 (same) |
| raw-window-handle | 0.6.2 | ABSENT |
| naga | 30.0.1 | PRESENT naga-30.0.2 (different patch) |
| glam | 0.34.1 | PRESENT glam-0.34.3 |
| bytemuck | 1.25.2 | PRESENT bytemuck-1.25.2 (same) |
| log | 0.4.34 | PRESENT log-0.4.35 |
| rayon | 1.12.0 | ABSENT |
| parking_lot | 0.13.0 | PRESENT parking_lot-0.12.5 (different major) |
| crossbeam-channel | 0.5.17 | ABSENT |
| libc | 0.2.191 | ABSENT (target windows) |
| libloading | 0.9.0 | PRESENT libloading-0.8.9 |
| lz4_flex | 0.14.0 | ABSENT |
| png | 0.18.1 | PRESENT png-0.18.1 (same) |
| rustc-hash | 2.1.3 | ABSENT |
| arboard | 3.7.0 | PRESENT arboard-3.7.0 (same) |
| iroh | 1.4.1 | ABSENT |
| tokio | 1.54.1 | ABSENT |
| zip | 2.6.1 | ABSENT |
| kira | 0.12.5 | ABSENT (Pebble uses rodio 0.23.0 + cpal 0.18.2 + symphonia 0.5.5) |
| serde | 1.0.229 | PRESENT serde-1.0.229 (same) |
| serde_json | 1.0.154 | PRESENT serde_json-1.0.154 (same) |
| reqwest | 0.13.5 | ABSENT (Pebble uses ureq 3.6.0) |
| rustls | 0.23.46 | ABSENT (Pebble uses native-tls/schannel) |
| webpki-roots | 1.0.10 | ABSENT |
| sha2 | 0.11.1 | PRESENT sha2-0.10.9 (different major) |
| mimalloc | 0.1.52 | ABSENT |
| parry3d-f64 | 0.31.1 | ABSENT |
| winresource / syn / quote / proc-macro2 / jni (build/android) | present in lock | ABSENT (build-time only) |
| http | 1.5.0 (transitive) | PRESENT http-1.6.0 |
| hyper | 1.12.0 (transitive) | ABSENT |
| tower | 0.5.3 (transitive) | ABSENT |
| wasm-bindgen | 0.2.129 (transitive) | ABSENT |
| web-sys | 0.3.106 (transitive) | ABSENT |
| axum | ABSENT | ABSENT |
| leptos / leptos_axum | ABSENT | ABSENT |
| trunk | ABSENT | ABSENT |
| dioxus | ABSENT | ABSENT |
| actix-web / rocket / warp / diesel / sqlx / yew / sycamore | ABSENT | ABSENT |

Crates present in Pebble that Weft does NOT have (selection): image 0.25.10, fontdue 0.9.5, ttf-parser 0.25.1, rodio 0.23.0, cpal 0.18.2, the symphonia 0.5.5 family, ureq 3.6.0 / ureq-proto 0.7.2, native-tls 0.2.18, schannel 0.1.30, glow 0.17.0, base64 0.23.1, windows 0.62.2, encoding_rs 0.8.44, clipboard-win 5.5.0.

## (d) Strings in `Pebble.exe` (.data + .rdata)

Script: `%LOCALAPPDATA%\Temp\opencode\user-launch\weft_check.py` (pefile 2024.8.26, printable ASCII runs >= 6 chars, case-insensitive, VA = image base + section RVA + offset). Image base `0x140000000`; `.data` VA `0x142627000` (625,152 bytes), `.rdata` VA `0x1426c0000` (11,323,904 bytes).

| needle | `.data` hits | `.rdata` hits | what the hits are |
|---|---|---|---|
| `weft` | 0 | 16 | only game content: gear effects `"Charge Weft"` / `"World Weft"` and their localized strings (e.g. `0x142840424: "Charge Weft": "Tejido de Carga"`, `0x142c480df: {"id": "gear-effect-charge-weft","name": "Charge Weft",...`) |
| `leptos` | 0 | 0 | — |
| `axum` | 0 | 0 | — |
| `tower` | 0 | 301 | only game content: `"wizard_tower"`, `"The Wizard's Door"`, `src/towerbooks.rs`, `src/multiplayer/tower_shield.rs`, `"Wizard's Tower"`, `map/tower`, ... |
| `hyper` | 0 | 4 | `MetaHyperTurbo` (key names, `0x14272a8dc`), and `pxfm-0.1.30/src/hyperbolic/acosh.rs` (`0x143055212`), `.../atanh.rs` (`0x1430cf112`) — the `pxfm` math crate, not hyper |
| `wasm-bindgen` | 0 | 0 | — |

Crate path / module name prefix containing `weft`, across ALL sections for patterns `weft[_\-]`, `weft_engine`, `weft_render`, `Weft-Rust`, `vortexso4` (case-insensitive): **0 hits** (the only `weft` matches in `.rdata` are the two gear-effect names/translations above; no `weft`-prefixed source path exists).

Example verbatim hits:
- `0x14277dc4f:     "Charge Weft": "Charge Weft",`
- `0x1427d1f84:     "World Weft": "World Weft",`
- `0x1426e8366: om {place}fizzlesrc/towerbooks.rs`
- `0x143055212: 57f/pxfm-0.1.30/src/hyperbolic/acosh.rs`

## (e) Our engine notes and docs

- `docs/src/ENGINE.md:3-5` (verbatim):
  > `Pebble runs on a custom in-house Rust engine. It is not Bevy, Unity, Godot or`
  > `Unreal: there is no ECS framework, no editor and no asset pipeline crate - the`
  > `engine, the game and the content live in one `pebble` crate and one binary.`
- `docs/src/ENGINE.md:30-39` Stack table (verbatim rows):
  > `| graphics | `wgpu` 30.0.2 (`wgpu-core`, `wgpu-hal`, `naga`) |`
  > `| windowing | `winit` 0.30.13, `raw-window-handle` |`
  > `| GL fallback | `glow`, `glutin_wgl_sys` |`
  > `| math | `glam` (`src/i32/ivec2.rs`, `src/i32/ivec3.rs`) |`
  > `| imaging | `image` 0.25.10, `fontdue` |`
  > `| audio | `rodio` 0.23.0, `cpal`/WASAPI, `symphonia` (AAC, ADTS, FLAC, Vorbis, MP3 layer III) |`
  > `| HTTP/TLS | `hyper`-style client (`src/client/*`, `src/header/map.rs`), `native-tls` -> SChannel (`src/imp/schannel.rs`) |`
  > `| serialisation | `serde` (internally tagged enums, `docs/protocol/PROTOCOL.md:29-30`) |`
- `README.md:179-182` ("Engine summary", verbatim):
  > `Not Bevy/Unity/Godot/Unreal. A custom in-house Rust engine over **wgpu 30.0.2**`
  > `(`wgpu-core`, `wgpu-hal`, `naga`) with **winit 0.30.13**, `glow`/`glutin_wgl_sys` for`
  > `GL, `glam`, `image`, `fontdue`, `rodio`/`cpal`/`symphonia`, `ureq`/`native-tls``
  > `(SChannel). ...`
- `_re/FINDINGS.md:14`:
  > `Engine: custom Rust engine on wgpu 30.0.2 / winit 0.30.13 (see previous analysis).`

Mentions of Weft in the repo: **none** in our documentation. Case-insensitive grep of `docs/src/ENGINE.md`, `README.md`, `_re/FINDINGS.md`: 0 lines. The only `weft` matches in the repo are game content: `_re/extracted/embedded_tables.jsonl:890` (`{"id": "gear-effect-charge-weft","name": "Charge Weft",...`) and `_re/extracted/embedded_tables.jsonl:949` (`{"id": "gear-effect-world-weft","name": "World Weft",...`), plus the derived `.opencode-findings/2103/mobkinds_*.txt` dumps of those strings.

One documentation nuance: `docs/src/ENGINE.md:38` and `:111` say "`hyper`-style client (`src/client/*`, `src/header/map.rs`)" and list `hyper (client/*, header/*, uri/*)` as a vendored third-party tree. The 2301 source map shows no `hyper` crate at all; the matching paths are `http-1.6.0/src/header/map.rs`, `http-1.6.0/src/header/name.rs`, `http-1.6.0/src/header/value.rs`, `http-1.6.0/src/uri/*` and `ureq-proto-0.7.2/src/client/*`. So the HTTP stack is `http 1.6.0` + `ureq 3.6.0`/`ureq-proto 0.7.2` + `native-tls 0.2.18`/`schannel 0.1.30`, which is also unrelated to Weft (Weft uses `tokio` + `reqwest 0.13` + `rustls 0.23` + `iroh 1`).

## (f) Verdict

**Pebble's client is NOT built on Weft.** Weft (`github.com/Weft-Rust/Weft`, master, v26.12.2, MPL-2.0) is an independent Rust voxel-sandbox game engine whose game runs as a mod over its own `weft_*` crates (`weft_engine`, `weft_render`, `weft_vulkan`, `weft_wgpu`, `weft_abi`, `weft_sdk`, `weft_noise`); it uses tokio 1.54, iroh 1.4, kira 0.12.5 audio, parry3d-f64 physics, rayon, mimalloc and reqwest/rustls, and contains no axum/leptos/trunk/dioxus web-framework crates. Pebble 2301's 95 third-party crates from the panic-location map contain none of the `weft_*` crates and none of Weft's distinguishing dependencies; the only shared crates are generic Rust ecosystem/graphics crates (wgpu 30.x, naga 30.x, winit 0.30.13, ash 0.38, glam 0.34.x, bytemuck 1.25.2, png 0.18.1, arboard 3.7.0, gpu-allocator 0.28.0, serde/serde_json 1.0.229/1.0.154, log, libloading, parking_lot, sha2, http), and several of those differ in version (wgpu/naga 30.0.2 vs 30.0.1, glam 0.34.3 vs 0.34.1, parking_lot 0.12.5 vs 0.13.0, sha2 0.10.9 vs 0.11.1, libloading 0.8.9 vs 0.9.0, http 1.6.0 vs 1.5.0). The binary and the source map contain no `weft` crate path at all (only the in-game gear effect names "Charge Weft"/"World Weft"), and our engine notes describe Pebble as a custom in-house Rust engine over wgpu 30.0.2 / winit 0.30.13 with one `pebble` crate and one binary. **Caveat:** the panic-location map only lists crates that have panic sites compiled into the binary, so absence is strong but not absolute proof that no Weft code linked; however, the absence of every Weft crate name/path string in the binary, of Weft's distinctive crates (tokio, iroh, kira, parry3d-f64, rayon, mimalloc, lz4_flex, zip, reqwest/rustls), and of any `weft` path in the 4 MB source map, combined with the different audio/networking/HTTP stacks, makes "based on Weft" untenable. The two projects are in the same genre (Rust voxel sandbox on wgpu 30) and share generic graphics crates, but they are independent engines.

