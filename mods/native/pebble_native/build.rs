//! Build script for the native mod DLL: discover extra native mods and
//! generate the launcher manifest.
//!
//! A native mod is a directory `<root>/<mod>/native/` containing `mod.rs` (the
//! Rust module) and `manifest.json` (a JSON array of hook entries).  The extra
//! mod roots are the same ones the Python-mod loader uses (see
//! `mods/clientside/src/build_pbmod.py`), in precedence order:
//!
//! 1. `PEBBLE_EXTRA_MODS` (os.pathsep-separated roots) - when the variable is
//!    set it replaces the sibling checkout; an explicitly empty value disables
//!    extra mods entirely;
//! 2. otherwise the sibling `../znw_pb-server/mods` checkout;
//! 3. always the `mods/znw/mods` submodule checkout.
//!
//! Cargo passes the launcher's environment to this script, so
//! `native_mods.build_dll` does not need extra arguments: `PEBBLE_EXTRA_MODS`
//! reaches the build through the inherited environment.
//!
//! Outputs:
//! * `$OUT_DIR/extra_native_mods.rs` - `#[path = "..."] pub mod <mod>;` lines
//!   plus a `registry(&mut Vec<Hook>)`, included by `src/lib.rs`;
//! * `<crate>/manifest.json` - the merged manifest the launcher test reads
//!   (gitignored, marked GENERATED).
//!
//! Without extra native mods the generated registry is empty and the DLL is
//! exactly the pebble-re-owned mod set.

use std::env;
use std::fs;
use std::path::{Path, PathBuf};

const EXTRA_ENV: &str = "PEBBLE_EXTRA_MODS";
const ZNW_DIR: &str = "znw_pb-server";
const MANIFEST_FILE: &str = "manifest.json";
const PATH_SEP: char = if cfg!(windows) { ';' } else { ':' };

/// One discovered native mod: `<dir>/mod.rs` + `<dir>/manifest.json`.
struct NativeMod {
    /// Rust module identifier used in the generated registry.
    module: String,
    /// The mod's `native/` directory.
    dir: PathBuf,
    /// `<dir>/manifest.json`.
    manifest: PathBuf,
    /// Human-readable root the mod came from (for the manifest's sources).
    origin: String,
    /// The mod folder name (`hub_preview`).
    folder: String,
}

fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    if Path::new("manifest").is_dir() {
        println!("cargo:rerun-if-changed=manifest");
    }
    println!("cargo:rerun-if-env-changed={EXTRA_ENV}");

    let repo = repo_root();
    let roots = extra_mod_roots(&repo);
    let mods = discover(&roots);
    write_module_registry(&mods);
    write_manifest(&mods);
}

/// The pebble-re checkout root (this crate is `<repo>/mods/native/pebble_native`).
fn repo_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .ancestors()
        .nth(3)
        .expect("crate lives at <repo>/mods/native/pebble_native")
        .to_path_buf()
}

/// `[(root, origin)]` extra-mod roots in precedence order; mirrors
/// `build_pbmod.extra_mod_sources` (see the module docs).
fn extra_mod_roots(repo: &Path) -> Vec<(PathBuf, String)> {
    let mut roots = Vec::new();
    match env::var_os(EXTRA_ENV) {
        Some(raw) => {
            let raw = raw.to_string_lossy().into_owned();
            if raw.trim().is_empty() {
                // Explicitly empty: extra mods are disabled, submodule included.
                return roots;
            }
            for part in raw.split(PATH_SEP) {
                if !part.trim().is_empty() {
                    roots.push((PathBuf::from(part.trim()), EXTRA_ENV.to_string()));
                }
            }
        }
        None => roots.push((
            repo.parent().unwrap_or(repo).join(ZNW_DIR).join("mods"),
            format!("{ZNW_DIR} (sibling)"),
        )),
    }
    roots.push((
        repo.join("mods").join("znw").join("mods"),
        format!("{ZNW_DIR} (submodule)"),
    ));
    roots
}

fn discover(roots: &[(PathBuf, String)]) -> Vec<NativeMod> {
    let mut mods: Vec<NativeMod> = Vec::new();
    let mut seen = std::collections::BTreeSet::new();
    for (root, origin) in roots {
        if !root.is_dir() {
            continue;
        }
        println!("cargo:rerun-if-changed={}", root.display());
        let mut children: Vec<PathBuf> = fs::read_dir(root)
            .unwrap_or_else(|exc| panic!("{}: {exc}", root.display()))
            .filter_map(Result::ok)
            .map(|entry| entry.path())
            .filter(|path| path.is_dir())
            .collect();
        children.sort();
        for folder in children {
            let native = folder.join("native");
            if !native.join("mod.rs").is_file() {
                continue;
            }
            println!("cargo:rerun-if-changed={}", native.display());
            let name = folder
                .file_name()
                .map(|name| name.to_string_lossy().into_owned())
                .unwrap_or_default();
            if !seen.insert(name.clone()) {
                println!(
                    "cargo:warning=native mod {name} already found in a higher-priority root; \
                     skipping {}",
                    folder.display()
                );
                continue;
            }
            let manifest = native.join("manifest.json");
            if !manifest.is_file() {
                panic!("{}: native mod without native/manifest.json", folder.display());
            }
            mods.push(NativeMod {
                module: module_name(&name),
                dir: native,
                manifest,
                origin: origin.clone(),
                folder: name,
            });
        }
    }
    mods
}

/// Turn a folder name into a Rust module identifier (`hub-preview` ->
/// `hub_preview`, `match` -> `m_match`, `1x` -> `m_1x`).
fn module_name(folder: &str) -> String {
    let mut name: String = folder
        .chars()
        .map(|ch| if ch.is_ascii_alphanumeric() { ch } else { '_' })
        .collect();
    if name.is_empty() {
        name.push_str("mod");
    }
    const KEYWORDS: &[&str] = &[
        "as", "break", "const", "continue", "crate", "dyn", "else", "enum", "extern", "false",
        "fn", "for", "if", "impl", "in", "let", "loop", "match", "mod", "move", "mut", "pub",
        "ref", "return", "self", "Self", "static", "struct", "super", "trait", "true", "type",
        "unsafe", "use", "where", "while", "abstract", "become", "box", "do", "final", "macro",
        "override", "priv", "typeof", "unsized", "virtual", "yield", "try", "gen",
    ];
    if name.chars().next().is_some_and(|ch| ch.is_ascii_digit()) || KEYWORDS.contains(&name.as_str())
    {
        name.insert_str(0, "m_");
    }
    name
}

fn write_module_registry(mods: &[NativeMod]) {
    let out = PathBuf::from(env::var("OUT_DIR").expect("OUT_DIR"))
        .join("extra_native_mods.rs");
    let mut code = String::from(
        "// @generated by build.rs from the extra-mod roots; do not edit.\n\
         // One `#[path]` module per `<root>/<mod>/native/mod.rs`, so a znw-owned\n\
         // native mod compiles into pebble_native.dll using only its public API.\n",
    );
    for native in mods {
        code.push_str(&format!(
            "#[path = \"{}\"]\npub mod {};\n\n",
            rust_string(&native.dir.join("mod.rs")),
            native.module
        ));
    }
    code.push_str(
        "/// Extend `hooks` with every discovered extra native mod's registry.\n\
         pub fn registry(_hooks: &mut Vec<crate::Hook>) {\n",
    );
    for native in mods {
        code.push_str(&format!("    _hooks.extend({}::registry());\n", native.module));
    }
    code.push_str("}\n");
    write_if_changed(&out, code.as_bytes());
}

fn write_manifest(mods: &[NativeMod]) {
    let crate_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let manifest_dir = crate_dir.join("manifest");
    let mut sources: Vec<(String, PathBuf)> = Vec::new();
    if manifest_dir.is_dir() {
        let mut files: Vec<PathBuf> = fs::read_dir(&manifest_dir)
            .unwrap_or_else(|exc| panic!("{}: {exc}", manifest_dir.display()))
            .filter_map(Result::ok)
            .map(|entry| entry.path())
            .filter(|path| path.extension().is_some_and(|ext| ext == "json"))
            // Per-build overrides (`<mod>-2001.json`) are selected by the
            // launcher for the target build; merging them here would duplicate
            // hook ids.  Same rule as `native_mods.manifest_sources`.
            .filter(|path| {
                !path.file_stem().is_some_and(|stem| {
                    stem.to_string_lossy()
                        .rsplit('-')
                        .next()
                        .is_some_and(|tail| !tail.is_empty()
                            && tail.chars().all(|ch| ch.is_ascii_digit()))
                })
            })
            .collect();
        files.sort();
        for file in files {
            let label = format!(
                "pebble-re: manifest/{}",
                file.file_name().unwrap_or_default().to_string_lossy()
            );
            sources.push((label, file));
        }
    }
    for native in mods {
        sources.push((
            format!("{}: mods/{}/native", native.origin, native.folder),
            native.manifest.clone(),
        ));
    }

    let mut fragments = Vec::new();
    let mut ids: Vec<String> = Vec::new();
    for (_label, path) in &sources {
        let text = fs::read_to_string(path)
            .unwrap_or_else(|exc| panic!("{}: {exc}", path.display()));
        let inner = array_inner(&text).unwrap_or_else(|| {
            panic!("{}: expected a JSON array of hook entries", path.display())
        });
        if inner.trim().is_empty() {
            continue;
        }
        for id in hook_ids(inner) {
            if ids.contains(&id) {
                panic!("duplicate native hook id {id} in {}", path.display());
            }
            ids.push(id);
        }
        fragments.push(inner.trim().to_string());
    }

    let mut json = String::from("{\n");
    json.push_str("  \"name\": \"pebble_native\",\n  \"version\": \"0.1.0\",\n");
    json.push_str(
        "  \"comment\": \"GENERATED by build.rs from manifest/*.json and every discovered \
         extra native mod's native/manifest.json - do not edit; see docs/tooling/NATIVE_MODS.md.\",\n",
    );
    json.push_str("  \"sources\": [");
    for (index, (label, _)) in sources.iter().enumerate() {
        if index > 0 {
            json.push_str(", ");
        }
        json.push('"');
        json.push_str(&json_escape(label));
        json.push('"');
    }
    json.push_str("],\n  \"hooks\": [\n    ");
    json.push_str(&fragments.join(",\n    "));
    json.push_str("\n  ]\n}\n");
    write_if_changed(&crate_dir.join(MANIFEST_FILE), json.as_bytes());
}

/// Contents of a JSON array file (the hook entries), or `None` when the text
/// is not a single array.
fn array_inner(text: &str) -> Option<&str> {
    let text = text.trim_start_matches('\u{feff}').trim();
    if text.starts_with('[') && text.ends_with(']') {
        Some(&text[1..text.len() - 1])
    } else {
        None
    }
}

/// Every `"id": "..."` value in a JSON fragment (ids are plain ASCII).
fn hook_ids(fragment: &str) -> Vec<String> {
    let mut ids = Vec::new();
    let mut index = 0;
    while let Some(found) = fragment[index..].find("\"id\"") {
        index += found + 4;
        let rest = &fragment[index..];
        let Some(colon) = rest.find(':') else { continue };
        let rest = &rest[colon + 1..];
        let Some(open) = rest.find('"') else { continue };
        let rest = &rest[open + 1..];
        let Some(close) = rest.find('"') else { continue };
        let id = &rest[..close];
        if !id.contains('\\') {
            ids.push(id.to_string());
            index += open + 1 + close + 1;
        }
    }
    ids
}

fn rust_string(path: &Path) -> String {
    path.to_string_lossy().replace('\\', "/").replace('"', "\\\"")
}

fn json_escape(text: &str) -> String {
    text.replace('\\', "/").replace('"', "\\\"")
}

fn write_if_changed(path: &Path, bytes: &[u8]) {
    if fs::read(path).is_ok_and(|existing| existing == bytes) {
        return;
    }
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)
            .unwrap_or_else(|exc| panic!("{}: {exc}", parent.display()));
    }
    fs::write(path, bytes).unwrap_or_else(|exc| panic!("{}: {exc}", path.display()));
}
