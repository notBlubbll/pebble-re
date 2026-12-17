"""Rotate the Hall's realm portals to fresh random dimensions.

The 1207 client stores Hall portal bindings in its saved progress
(`portal_origins`, `book.return_doors`, `book.came`) and generates each
destination world from the matching `book.list` Dim record.  The local
server owns the progress stream, so it can replace those bindings with a
fresh set of dimensions every rotation interval.
"""
import base64
import copy
import gzip
import json
import os
import random
import time
import zlib


DEFAULT_INTERVAL = 600
STATE_NAME = "hub_portals.json"

# Canonical Hall portal frames (stands/axis from the 1207 Hall template).
HUB_DOORS = [
    {
        "aperture": {"id": 0, "stands": [[53, 65, 46]], "axis": 1, "color": 0,
                     "dest": None, "hue": None, "name": None, "book": None,
                     "closing": 0.0, "shut": 0.0},
        "pencil": None, "feet": [54.34, 65.0, 46.40843], "yaw": -1.5707964,
    },
    {
        "aperture": {"id": 0, "stands": [[55, 65, 37]], "axis": 0, "color": 0,
                     "dest": None, "hue": None, "name": None, "book": None,
                     "closing": 0.0, "shut": 0.0},
        "pencil": None, "feet": [55.71143, 65.0, 38.34], "yaw": -3.1415927,
    },
    {
        "aperture": {"id": 0, "stands": [[61, 65, 37]], "axis": 0, "color": 0,
                     "dest": None, "hue": None, "name": None, "book": None,
                     "closing": 0.0, "shut": 0.0},
        "pencil": None, "feet": [61.652958, 65.0, 38.34], "yaw": -3.1415927,
    },
    {
        "aperture": {"id": 0, "stands": [[61, 65, 91]], "axis": 0, "color": 0,
                     "dest": None, "hue": None, "name": None, "book": None,
                     "closing": 0.0, "shut": 0.0},
        "pencil": None, "feet": [61.493908, 65.0, 90.66], "yaw": 0.0,
    },
    {
        "aperture": {"id": 0, "stands": [[67, 65, 37]], "axis": 0, "color": 0,
                     "dest": None, "hue": None, "name": None, "book": None,
                     "closing": 0.0, "shut": 0.0},
        "pencil": None, "feet": [67.443695, 65.0, 38.34], "yaw": -3.1415927,
    },
    {
        "aperture": {"id": 0, "stands": [[73, 65, 91]], "axis": 0, "color": 0,
                     "dest": None, "hue": None, "name": None, "book": None,
                     "closing": 0.0, "shut": 0.0},
        "pencil": None, "feet": [73.463745, 65.0, 90.66], "yaw": 0.0,
    },
    {
        "aperture": {"id": 0, "stands": [[75, 65, 82]], "axis": 1, "color": 0,
                     "dest": None, "hue": None, "name": None, "book": None,
                     "closing": 0.0, "shut": 0.0},
        "pencil": None, "feet": [74.66, 65.0, 82.4489], "yaw": 1.5707964,
    },
    {
        "aperture": {"id": 0, "stands": [[75, 65, 87]], "axis": 1, "color": 0,
                     "dest": None, "hue": None, "name": None, "book": None,
                     "closing": 0.0, "shut": 0.0},
        "pencil": None, "feet": [74.66, 65.0, 87.83569], "yaw": 1.5707964,
    },
]

_ADJECTIVES = (
    "Amber", "Ashen", "Azure", "Beryl", "Cinder", "Cobalt", "Crimson", "Dawn",
    "Dusk", "Ember", "Frost", "Gilded", "Hollow", "Indigo", "Ivory", "Jade",
    "Lunar", "Misty", "Mossy", "Obsidian", "Opal", "Quartz", "Rust", "Sable",
    "Scarlet", "Shadow", "Silver", "Solar", "Storm", "Thorn", "Umber", "Verdant",
)
_NOUNS = (
    "Atoll", "Bastion", "Bloom", "Cairn", "Canopy", "Cascade", "Cavern", "Citadel",
    "Cove", "Crown", "Drift", "Expanse", "Falls", "Garden", "Glade", "Grove",
    "Harbor", "Haven", "Hollow", "Isle", "Labyrinth", "Lagoon", "Meadow", "Oasis",
    "Peak", "Reach", "Ridge", "Sanctum", "Spire", "Tide", "Vale", "Wilds",
)

# A complete Dim record used only when no saved progress template exists.
_FALLBACK_TEMPLATE = json.loads(r'''{"key":"r-b3e62fb467adf4ce","name":"Fallback","seed":12963101029312623822,"kind":"Hell","gravity":1.0,"day":0.0,"hour":18000.0,"sky":[0.0572,0.082359284,0.22],"fog":[0.3,0.24919239,0.102],"poison":true,"ocean":false,"lands":[12,0,5,13],"form":0,"extras":0,"ores":3,"mix":0,"mobs":2,"beds":1,"haze":0,"weather":0,"flavour":0,"sets":0,"haunted":false,"recipe":{"version":1,"palette":"Free","terrain":{"pattern":"Natural","solids":null,"block_grid":null,"biome_cells":7,"biomes":"Natural","relief":17.682526,"noise_cells":20,"octaves":3,"persistence":0.42600176,"ridge":0.0,"mountains":"Natural","caves":"Labyrinth","cave_roof_patches":null,"cave_scale":1.3913484,"trees":"Natural","structures":"Scattered"},"daylight":{"start":18000.0,"speed":0.0},"weather":{"phases":[{"phase":"Clear","ticks":10140}],"offset_ticks":4535},"fog":{"Light":{"reach":114}},"poison_air":true,"ambient":"None","mobs":{"only":null,"hostile_pigs":false,"pose":"Sideways","winged":true,"quiet_arrival":true,"solitary":false,"reverse_walkers":false,"sunlit_hoppers":false,"big_jelly":false},"world_rules":{"silk_harvest":false,"drop_blocks":false,"liquid_up":false,"cave_low_gravity":true,"lightning":{"daylight":false,"from_void":false,"target":"Ordinary"}},"gravity_flip_ticks":null,"slow_breath_at_rest":false,"trim":3938698881,"materials":{"stone":61867,"accent":60431,"wood":59954,"ore":[58534,58411]},"loot":{"family":"Hell","quantity":"Normal"},"deal":"Wild"},"terrain_version":8}''')


def dim_key_for_seed(seed):
    return f"book-{seed:016x}"


def r_key_for_dim(dim_key):
    return "r-" + dim_key[5:] if isinstance(dim_key, str) and dim_key.startswith("book-") else dim_key


def dim_key_for_r_key(r_key):
    return "book-" + r_key[2:] if isinstance(r_key, str) and r_key.startswith("r-") else r_key


def decode_progress_pages(pages):
    """Decode a saved progress page list into its JSON object."""
    if not isinstance(pages, list) or not pages:
        raise ValueError("invalid progress pages")
    ordered = sorted(pages, key=lambda p: p.get("index", 0))
    blob = b"".join(base64.b64decode(p.get("data", ""), validate=True) for p in ordered)
    decoder = zlib.decompressobj(31)
    raw = decoder.decompress(blob, 64 * 1024 * 1024 + 1)
    if len(raw) > 64 * 1024 * 1024 or not decoder.eof or decoder.unused_data:
        raise ValueError("invalid or oversized progress stream")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("progress must be a JSON object")
    return data


def encode_progress_pages(progress, chunk_size=7500):
    """Encode a progress JSON object into server progress pages."""
    blob = gzip.compress(json.dumps(progress, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    chunks = [blob[i:i + chunk_size] for i in range(0, len(blob), chunk_size)]
    return [{"type": "progress", "index": i, "total": len(chunks),
             "data": base64.b64encode(chunk).decode("ascii")}
            for i, chunk in enumerate(chunks)]


def _door_key(door):
    aperture = door.get("aperture", {})
    stands = tuple(tuple(s) for s in aperture.get("stands", []))
    return stands, aperture.get("axis")


_DOOR_KEYS = {_door_key(door): door for door in HUB_DOORS}


def load_templates(state_dir, exclude_keys=()):
    """Collect distinct Dim records from saved progress files."""
    excluded = set(exclude_keys)
    templates = []
    seen = set()
    try:
        names = sorted(os.listdir(state_dir))
    except OSError:
        names = []
    for name in names:
        if not (name.startswith("progress-") and name.endswith(".json")):
            continue
        path = os.path.join(state_dir, name)
        try:
            with open(path, encoding="utf-8") as fh:
                pages = json.load(fh)
            progress = decode_progress_pages(pages)
        except (OSError, ValueError, TypeError, KeyError, zlib.error):
            continue
        book = progress.get("book") if isinstance(progress, dict) else None
        records = book.get("list") if isinstance(book, dict) else None
        if not isinstance(records, list):
            continue
        for record in records:
            if not isinstance(record, dict):
                continue
            key = record.get("key")
            seed = record.get("seed")
            if (not isinstance(key, str) or not key.startswith("r-")
                    or type(seed) is not int or key in excluded or key in seen):
                continue
            templates.append(copy.deepcopy(record))
            seen.add(key)
    if not templates:
        templates.append(copy.deepcopy(_FALLBACK_TEMPLATE))
    return templates


def _fresh_name(rng, used):
    for _ in range(200):
        name = f"{rng.choice(_ADJECTIVES)} {rng.choice(_NOUNS)}"
        if name not in used:
            used.add(name)
            return name
    name = f"Realm {rng.getrandbits(24):06x}"
    used.add(name)
    return name


def _vary_recipe(rng, record):
    """Small safe recipe variation so repeated templates do not feel identical."""
    recipe = record.get("recipe")
    if not isinstance(recipe, dict):
        return
    palette = recipe.get("palette")
    if isinstance(palette, dict) and isinstance(palette.get("Coordinated"), dict):
        hue = palette["Coordinated"].get("hue")
        if isinstance(hue, (int, float)):
            palette["Coordinated"]["hue"] = (float(hue) + rng.random()) % 1.0
    terrain = recipe.get("terrain")
    if isinstance(terrain, dict):
        relief = terrain.get("relief")
        if isinstance(relief, (int, float)) and relief > 0:
            terrain["relief"] = round(max(2.0, min(40.0, float(relief) * rng.uniform(0.8, 1.2))), 4)
    if isinstance(recipe.get("trim"), int):
        recipe["trim"] = rng.getrandbits(32)


def generate_rotation(slot, state_dir, previous=None, interval=DEFAULT_INTERVAL):
    """Create a fresh rotation of 8 distinct hub dimension records."""
    previous = previous if isinstance(previous, dict) else {}
    known = [k for k in previous.get("known_keys", []) if isinstance(k, str)]
    templates = load_templates(state_dir, exclude_keys=known)
    rng = random.Random((int(slot) * 0x9E3779B97F4A7C15) ^ 0x48554250)
    order = list(range(len(templates)))
    rng.shuffle(order)
    used_seeds = set()
    used_names = set()
    dimensions = []
    for index in range(len(HUB_DOORS)):
        template = templates[order[index % len(order)]]
        while True:
            seed = 0xb3e62f0000000000 | rng.getrandbits(40)
            if seed not in used_seeds:
                break
        used_seeds.add(seed)
        record = copy.deepcopy(template)
        record["key"] = f"r-{seed:016x}"
        record["seed"] = seed
        record["name"] = _fresh_name(rng, used_names)
        _vary_recipe(rng, record)
        info = {
            "key": dim_key_for_seed(seed),
            "title": record["name"],
            "seed": seed,
            "terrain": record.get("terrain_version", 8),
        }
        if isinstance(record.get("custom"), dict):
            info["custom"] = copy.deepcopy(record["custom"])
        dimensions.append({"record": record, "info": info})
    current_keys = [d["info"]["key"] for d in dimensions]
    history = dict(previous.get("history") or {})
    for entry in previous.get("dimensions") or []:
        try:
            info = entry["info"]
            history[info["key"]] = info
        except (KeyError, TypeError):
            pass
    for entry in dimensions:
        history[entry["info"]["key"]] = entry["info"]
    if len(history) > 256:
        history = dict(list(history.items())[-256:])
    known = (known + current_keys)[-4096:]
    return {"slot": int(slot), "interval": interval,
            "dimensions": dimensions, "known_keys": known,
            "history": history}


def load_state(state_dir):
    path = os.path.join(state_dir, STATE_NAME)
    try:
        with open(path, encoding="utf-8") as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        return None
    if (not isinstance(state, dict) or not isinstance(state.get("slot"), int)
            or not isinstance(state.get("dimensions"), list)
            or len(state["dimensions"]) != len(HUB_DOORS)):
        return None
    return state


def save_state(state_dir, state):
    path = os.path.join(state_dir, STATE_NAME)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(tmp, path)


def rotation_dimensions(rotation):
    """Return the server-side DimensionInfo dicts for the active rotation."""
    out = []
    if isinstance(rotation, dict):
        for entry in rotation.get("dimensions") or []:
            info = entry.get("info") if isinstance(entry, dict) else None
            if isinstance(info, dict) and isinstance(info.get("key"), str):
                out.append(copy.deepcopy(info))
    return out


def dimension_lookup(rotation):
    """Return all known generated dimension infos keyed by dimension key."""
    out = {}
    if not isinstance(rotation, dict):
        return out
    history = rotation.get("history")
    if isinstance(history, dict):
        for key, info in history.items():
            if isinstance(key, str) and isinstance(info, dict):
                out[key] = copy.deepcopy(info)
    for info in rotation_dimensions(rotation):
        out[info["key"]] = info
    return out


def apply_rotation(progress, rotation):
    """Bind all 8 Hall doors to the rotation's dimensions in a progress dict."""
    if not isinstance(progress, dict) or not isinstance(rotation, dict):
        return progress
    book = progress.get("book")
    if not isinstance(book, dict) or not isinstance(book.get("list"), list):
        return progress
    dimensions = rotation.get("dimensions") or []
    if len(dimensions) != len(HUB_DOORS):
        return progress
    known = [k for k in rotation.get("known_keys", []) if isinstance(k, str)]
    known_r = {r_key_for_dim(k) for k in known}
    current_r = {r_key_for_dim(d["info"]["key"]) for d in dimensions}

    # book.list: replace previously generated hub records, add the current ones.
    records = book["list"]
    records[:] = [r for r in records
                  if not (isinstance(r, dict) and r.get("key") in known_r)]
    present = {r.get("key") for r in records if isinstance(r, dict)}
    for entry in dimensions:
        record = copy.deepcopy(entry["record"])
        if record.get("key") not in present:
            records.append(record)
            present.add(record.get("key"))

    return_doors = book.get("return_doors")
    if not isinstance(return_doors, dict):
        return_doors = {}
        book["return_doors"] = return_doors
    came = book.get("came")
    if not isinstance(came, dict):
        came = {}
        book["came"] = came
    for key in list(return_doors):
        if key in known_r and key not in current_r:
            return_doors.pop(key, None)
    for key in list(came):
        if key in known_r and key not in current_r:
            came.pop(key, None)

    origins = progress.get("portal_origins")
    if not isinstance(origins, list):
        origins = []
        progress["portal_origins"] = origins
    existing_doors = {}
    kept = []
    for origin in origins:
        try:
            _dest, info = origin
            if (isinstance(info, dict) and isinstance(info.get("realm"), dict)
                    and info["realm"].get("kind") == "hall"
                    and isinstance(info.get("door"), dict)):
                key = _door_key(info["door"])
                if key in _DOOR_KEYS:
                    existing_doors.setdefault(key, info["door"])
                    continue
        except (TypeError, ValueError):
            pass
        kept.append(origin)
    for index, canonical in enumerate(HUB_DOORS):
        key = _door_key(canonical)
        door = copy.deepcopy(existing_doors.get(key, canonical))
        dim_key = dimensions[index]["info"]["key"]
        r_key = r_key_for_dim(dim_key)
        kept.append([{"kind": "dimension", "key": dim_key},
                     {"realm": {"kind": "hall"}, "door": copy.deepcopy(door)}])
        return_doors[r_key] = copy.deepcopy(door)
        came[r_key] = ["hall", list(door.get("feet", canonical["feet"])),
                       door.get("yaw", canonical["yaw"])]
    progress["portal_origins"] = kept
    return progress


def current_slot(interval, now=None):
    now = time.time() if now is None else now
    return int(now // interval)
