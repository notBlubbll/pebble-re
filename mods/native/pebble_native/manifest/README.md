# Native mod manifests

One JSON file per native mod, each a **JSON array of hook entries**:

```json
[
  {
    "id": "hub_preview.section_count",
    "mod": "hub-preview",
    "hook_va": "0x1401976D2",
    "original": "e8a99af5ff",
    "entry": "call",
    "resume_va": "0x1401976D7",
    "trampoline_export": "PEBBLE_TRAMP_HUB_PREVIEW_SECTION_COUNT",
    "exclude_patches": [],
    "description": "..."
  }
]
```

`build.rs` merges these files (sorted by name) with the `native/manifest.json`
of every extra native mod discovered in the extra-mod roots into the generated
`../manifest.json`; the launcher merges the same sources in memory
(`native_mods.load_manifest`). Hook ids must be unique across all sources, so
parallel port agents never edit a shared file: add `manifest/<mod>.json` and
your `src/mods/<mod>.rs` only.

Server-owned native mods keep their manifest next to their Rust module instead:
`<znw_pb-server>/mods/<name>/native/manifest.json`.
