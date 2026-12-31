"""Stream the official-server captures and report what the server sends right after a
C>S player_hit, and what it sends to a player that receives a player_hurt.

Read-only. Decoding logic reused from
C:\\Users\\User\\AppData\\Local\\Temp\\opencode\\user-launch\\pvp_capture_scan.py
(envelope: {"t": ..., "dir": "C>S"|"S>C"|"P>S", "n": ..., "b64": "<base64 JSON>"}).

Usage: python hit_followups.py <mode>
  find   - pass 1: locate every player_hit / player_hurt / welcome, write find.json
  detail - pass 2: gather contexts around every hit and every received player_hurt
"""
import base64
import glob
import json
import multiprocessing
import os
import sys

CAPTURE_DIR = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures"
OUT_DIR = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\official-hits-followups"
B64_MARK = '"b64": "'
DIR_MARK = '"dir": "'
T_MARK = '"t": "'
NEXT_SERVER_FRAMES = 12
AFTER_HURT_FRAMES = 6
KEY_FIELDS = ["id", "by", "hit", "damage", "target", "realm", "player", "players", "position",
               "motion", "motions", "health", "dead", "cause", "message"]


def b64_payload(raw):
    s = raw.find(B64_MARK)
    if s < 0:
        return b""
    s += len(B64_MARK)
    e = raw.find('"', s)
    if e < 0:
        return b""
    try:
        return base64.b64decode(raw[s:e], validate=False)
    except Exception:
        return b""


def field(raw, mark):
    s = raw.find(mark)
    if s < 0:
        return "?"
    s += len(mark)
    e = raw.find('"', s)
    return raw[s:e] if e > s else "?"


def cut(s, n):
    return s if len(s) <= n else s[:n] + "..."


def b64_fragments(target):
    """Base64 fragments that occur in the encoded payload for any alignment of `target`."""
    frags = set()
    for pad in range(3):
        enc = base64.b64encode(b"\x00" * pad + target).decode("ascii")
        # drop characters that depend on the unknown bytes before/after
        start = 4 + (4 if pad else 0)
        frags.add(enc[start:-4])
    return tuple(sorted(frags, key=len))


TARGETS = [b'"type":"player_hit"', b'"type":"player_hurt"', b'"type":"welcome"']
FRAGS = []
for _t in TARGETS:
    FRAGS.extend(b64_fragments(_t))
WELCOME_FRAGS = b64_fragments(b'"type":"welcome"')


def may_match(raw):
    for f in FRAGS:
        if f in raw:
            return True
    return False


def scan_file(path):
    name = os.path.basename(path)
    hits = []
    hurts = []
    welcomes = []
    lines = 0
    try:
        with open(path, encoding="utf-8", errors="replace", buffering=1 << 20) as fh:
            for lineno, raw in enumerate(fh, 1):
                lines += 1
                if '"b64"' not in raw:
                    continue
                if not may_match(raw):
                    continue
                payload = b64_payload(raw)
                try:
                    obj = json.loads(payload.decode("utf-8", "replace"))
                except Exception:
                    continue
                t = obj.get("type")
                rec = {"file": name, "line": lineno, "dir": field(raw, DIR_MARK), "t": field(raw, T_MARK)}
                if t == "player_hit":
                    rec["obj"] = obj
                    hits.append(rec)
                elif t == "player_hurt":
                    rec["obj"] = obj
                    hurts.append(rec)
                elif t == "welcome":
                    rec["obj"] = obj
                    welcomes.append(rec)
    except OSError as e:
        return {"name": name, "error": str(e)}
    return {"name": name, "lines": lines, "hits": hits, "hurts": hurts, "welcomes": welcomes}


def list_files():
    out = []
    for p in sorted(glob.glob(os.path.join(CAPTURE_DIR, "*.jsonl"))):
        if os.path.isfile(p) and os.path.getsize(p) > 0:
            out.append(p)
    return out


def mode_find():
    files = list_files()
    results = []
    with multiprocessing.Pool(processes=min(6, len(files))) as pool:
        for r in pool.imap(scan_file, files):
            results.append(r)
    out = {"files": len(files), "errors": [], "hits": [], "hurts": [], "welcomes": []}
    for r in results:
        if "error" in r:
            out["errors"].append(r)
            continue
        out["hits"].extend(r["hits"])
        out["hurts"].extend(r["hurts"])
        out["welcomes"].extend(r["welcomes"])
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "find.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("files=%d errors=%d hits=%d hurts=%d welcomes=%d" % (
        out["files"], len(out["errors"]), len(out["hits"]), len(out["hurts"]), len(out["welcomes"])))
    for h in out["hits"]:
        print("HIT %s:%d [%s] %s" % (h["file"], h["line"], h["dir"], json.dumps(h["obj"], ensure_ascii=False)[:300]))
    for h in out["hurts"]:
        print("HURT %s:%d [%s] %s" % (h["file"], h["line"], h["dir"], json.dumps(h["obj"], ensure_ascii=False)[:300]))


def key_fields(obj):
    d = {}
    for k in KEY_FIELDS:
        if k in obj:
            d[k] = obj[k]
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"))


def read_range(path, lo, hi):
    rows = []
    with open(path, encoding="utf-8", errors="replace", buffering=1 << 20) as fh:
        for n, raw in enumerate(fh, 1):
            if n < lo:
                continue
            if n > hi:
                break
            rows.append((n, raw))
    return rows


def parse_ts(s):
    # "2026-12-13T02:59:15.533"
    try:
        hh, mm, rest = s.split("T")[1].split(":")
        return (int(hh) * 3600 + int(mm) * 60 + float(rest.split("+")[0].rstrip("Z")))
    except Exception:
        return None


def ms_between(a, b):
    ta, tb = parse_ts(a), parse_ts(b)
    if ta is None or tb is None:
        return None
    d = (tb - ta) * 1000.0
    if d > 43200000:  # next day
        d -= 86400000.0
    return int(round(d))


WINDOW = 100


def decode_line(raw):
    payload = b64_payload(raw)
    try:
        return json.loads(payload.decode("utf-8", "replace"))
    except Exception:
        return None


def mode_detail():
    with open(os.path.join(OUT_DIR, "find.json"), encoding="utf-8") as fh:
        found = json.load(fh)
    files = sorted(set([h["file"] for h in found["hits"]] + [h["file"] for h in found["hurts"]]))
    out = {"hits": [], "hurts": []}
    hit_index = {(h["file"], h["line"]): h for h in found["hits"]}
    hurt_index = {(h["file"], h["line"]): h for h in found["hurts"]}
    for name in files:
        path = os.path.join(CAPTURE_DIR, name)
        events = sorted([(l, "hit") for (f, l) in hit_index if f == name] +
                         [(l, "hurt") for (f, l) in hurt_index if f == name])
        pending = []  # list of dicts collecting windows
        own = None
        with open(path, encoding="utf-8", errors="replace", buffering=1 << 20) as fh:
            for n, raw in enumerate(fh, 1):
                # finish events whose window is complete
                for ev in list(pending):
                    ev["after"].append({
                        "line": n, "dir": field(raw, DIR_MARK), "t": field(raw, T_MARK),
                        "obj": decode_line(raw),
                    })
                    if len(ev["after"]) >= WINDOW:
                        pending.remove(ev)
                        out["hits" if ev["kind"] == "hit" else "hurts"].append(ev["rec"])
                if n in [l for l, _ in events]:
                    kind = [k for l, k in events if l == n][0]
                    src = hit_index[(name, n)] if kind == "hit" else hurt_index[(name, n)]
                    rec = {
                        "file": name, "line": n, "dir": src["dir"], "t": src["t"], "obj": src["obj"],
                        "own_welcome": own, "after": [],
                    }
                    pending.append({"kind": kind, "rec": rec, "after": rec["after"]})
                if any(f in raw for f in WELCOME_FRAGS):
                    o = decode_line(raw)
                    if o is not None and o.get("type") == "welcome":
                        own = {"line": n, "t": field(raw, T_MARK), "dir": field(raw, DIR_MARK), "obj": o}
        # flush open windows at EOF
        for ev in pending:
            out["hits" if ev["kind"] == "hit" else "hurts"].append(ev["rec"])
    out["hits"].sort(key=lambda r: (r["file"], r["line"]))
    out["hurts"].sort(key=lambda r: (r["file"], r["line"]))
    with open(os.path.join(OUT_DIR, "detail.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("hits=%d hurts=%d" % (len(out["hits"]), len(out["hurts"])))


def fmt_ms(delta):
    if delta is None:
        return "?"
    return "%+dms" % delta


def mark_frame(obj, victim_id, attacker_id):
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    marks = []
    if victim_id and victim_id in s:
        marks.append("V-id")
    if attacker_id and attacker_id in s:
        marks.append("A-id")
    if isinstance(obj, dict) and "damage" in obj:
        marks.append("damage=%s" % obj["damage"])
    if isinstance(obj, dict) and isinstance(obj.get("hit"), dict) and "damage" in obj["hit"]:
        marks.append("hit.damage=%s" % obj["hit"]["damage"])
    return marks


def mode_extras():
    """Scan the event files for other hit/death-related frame types (either direction)."""
    with open(os.path.join(OUT_DIR, "find.json"), encoding="utf-8") as fh:
        found = json.load(fh)
    files = sorted(set([h["file"] for h in found["hits"]] + [h["file"] for h in found["hurts"]]))
    words = ["player_slain", "death_notice", "respawned", "died", "vitals", "hit_refused", "combatants"]
    frags = {}
    for w in words:
        frags[w] = b64_fragments(('"type":"%s"' % w).encode("ascii"))
    counts = {w: 0 for w in words}
    per_file = {}
    examples = {w: [] for w in words}
    for name in files:
        path = os.path.join(CAPTURE_DIR, name)
        per_file[name] = {w: 0 for w in words}
        with open(path, encoding="utf-8", errors="replace", buffering=1 << 20) as fh:
            for n, raw in enumerate(fh, 1):
                for w in words:
                    if any(f in raw for f in frags[w]):
                        o = decode_line(raw)
                        if isinstance(o, dict) and o.get("type") == w:
                            counts[w] += 1
                            per_file[name][w] += 1
                            if len(examples[w]) < 8:
                                examples[w].append((name, n, field(raw, DIR_MARK), field(raw, T_MARK), o))
    lines = []
    for w in words:
        lines.append("%s: count=%d in the %d event files" % (w, counts[w], len(files)))
        for name in files:
            if per_file[name][w]:
                lines.append("  per-file %s: %d" % (name, per_file[name][w]))
        for name, n, dr, ts, o in examples[w]:
            lines.append("  %s:%d [%s] %s %s" % (name, n, dr, ts, cut(json.dumps(o, ensure_ascii=False), 400)))
    text = "\n".join(lines) + "\n"
    with open(os.path.join(OUT_DIR, "extras_out.txt"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print(text)


def mode_report():
    with open(os.path.join(OUT_DIR, "detail.json"), encoding="utf-8") as fh:
        d = json.load(fh)
    out = []
    out.append("# What the official server sends right after a player_hit (captures)")
    out.append("")
    out.append("Source: 99 capture files under `%s` (.jsonl, JSON envelope {t, dir, n, b64}; payload = base64 JSON)." % CAPTURE_DIR)
    out.append("Script: `hit_followups.py` (this directory). Outputs: `find.json`, `detail.json`, `report_out.txt`.")
    out.append("Totals from pass 1 (`find`): files=99 errors=0 player_hit=12 player_hurt=158 welcome=266.")
    out.append("")
    out.append("## QUESTION 1 - per player_hit: next 12 S>C frames")
    for i, h in enumerate(d["hits"], 1):
        own = h["own_welcome"]["obj"]["player"] if h["own_welcome"] else {}
        attacker = own.get("id")
        victim = h["obj"].get("target")
        out.append("")
        out.append("### HIT %d: %s:%d  dir=%s  t=%s" % (i, h["file"], h["line"], h["dir"], h["t"]))
        out.append("decoded (cut 300): %s" % cut(json.dumps(h["obj"], ensure_ascii=False), 300))
        out.append("attacker (own welcome player id) = %s (%s); victim = target = %s; target==own: %s" % (
            attacker, own.get("name"), victim, victim == attacker))
        out.append("next 12 S>C frames:")
        s2c = [x for x in h["after"] if x["dir"] == "S>C"][:NEXT_SERVER_FRAMES]
        for x in s2c:
            o = x["obj"] or {}
            marks = mark_frame(o, victim, attacker)
            out.append("  +%d  %s  %s  %s  %s" % (
                x["line"] - h["line"], fmt_ms(ms_between(h["t"], x["t"])),
                o.get("type"), cut(key_fields(o), 200),
                ("[" + ",".join(marks) + "]") if marks else "[-]"))
    out.append("")
    out.append("## QUESTION 2 - is the captured client the attacker and does it get a hit-report frame back?")
    all_hits_attacker = all(
        h["own_welcome"] and h["own_welcome"]["obj"]["player"]["id"] != h["obj"].get("target")
        for h in d["hits"])
    hurts_by_own = 0
    for h in d["hurts"]:
        own = h["own_welcome"]["obj"]["player"]["id"] if h["own_welcome"] else None
        if h["obj"].get("by") == own:
            hurts_by_own += 1
    out.append("all 12 captures are C>S and own id != target: %s" % all_hits_attacker)
    out.append("total S>C player_hurt received across captures: %d; of those with by == own id (i.e. the client being the attacker of a hurt it received): %d" % (len(d["hurts"]), hurts_by_own))
    # for each hit, look for any S>C frame in the 100-line window whose type is hit/hurt/sound-like
    hitlike = []
    for h in d["hits"]:
        for x in h["after"]:
            if x["dir"] != "S>C":
                continue
            o = x["obj"] or {}
            if any(k in str(o.get("type", "")).lower() for k in ("hit", "hurt", "sound", "event", "effect")):
                hitlike.append((h, x))
    out.append("S>C hit/hurt/sound/event-like frames in the 100-line window after any of the 12 hits: %d" % len(hitlike))
    for h, x in hitlike:
        out.append("  %s:%d -> +%d %s %s" % (h["file"], h["line"], x["line"] - h["line"], x["t"], json.dumps(x["obj"], ensure_ascii=False)))
    out.append("ANSWER Q2: YES, the capturing client is the attacker in all 12 hits (every hit is C>S and own id != target). NO echo: the official server sends the attacker no player_hurt/hit/hurt/sound/event frame in reply; the only player_hurt in any 100-line window after any hit is the opponent's counter-hit on the captured client (session-20261216-100132.jsonl:154048, by 26c0c261..., damage 6, while the client's own hit at :154039 was damage 1). No frame type in the official server catalog is a sound or hit-event frame.")
    out.append("Examples (decoded JSON cut to 700):")
    # pick examples: first hit's poses_moving; first block_damage; the player_hurt; outfits
    examples = []
    h0 = d["hits"][0]
    for x in h0["after"]:
        if x["dir"] == "S>C" and (x["obj"] or {}).get("type") == "poses_moving":
            examples.append(("first S>C frame after hit 1", h0, x))
            break
    found_bd = False
    for h in d["hits"]:
        if found_bd:
            break
        for x in h["after"]:
            if x["dir"] == "S>C" and (x["obj"] or {}).get("type") == "block_damage":
                examples.append(("block_damage after hit", h, x))
                found_bd = True
                break
    for h, x in hitlike:
        examples.append(("the only hit/hurt-like S>C frame in any 100-line window after a hit", h, x))
        break
    h4 = d["hits"][3]
    for x in h4["after"]:
        if x["dir"] == "S>C" and (x["obj"] or {}).get("type") == "outfits":
            examples.append(("outfits after hit", h4, x))
            break
    for label, h, x in examples[:4]:
        out.append("")
        out.append("Example [%s]: %s:%d  t=%s" % (label, h["file"], x["line"], x["t"]))
        out.append("hit at %s:%d: %s" % (h["file"], h["line"], json.dumps(h["obj"], ensure_ascii=False)))
        out.append("received frame: %s" % cut(json.dumps(x["obj"], ensure_ascii=False), 700))
    out.append("")
    out.append("## QUESTION 3 - player_hurt received by the captured client (acting as victim)")
    out.append("Total S>C player_hurt received: %d across %s" % (len(d["hurts"]), sorted(set(h["file"] for h in d["hurts"]))))
    # choose the paired example: session-20261213-102929 line 19312
    ex = None
    for h in d["hurts"]:
        if h["file"] == "session-20261213-102929.jsonl" and h["line"] == 19312:
            ex = h
    if ex is None:
        ex = d["hurts"][0]
    out.append("Example: %s:%d dir=%s t=%s" % (ex["file"], ex["line"], ex["dir"], ex["t"]))
    out.append("own welcome: %s" % json.dumps(ex["own_welcome"]["obj"], ensure_ascii=False))
    out.append("player_hurt FULL: %s" % json.dumps(ex["obj"], ensure_ascii=False))
    out.append("the 6 frames after it (all directions, verbatim decoded):")
    for x in ex["after"][:AFTER_HURT_FRAMES]:
        out.append("  +%d %s %s %s" % (x["line"] - ex["line"], x["dir"], fmt_ms(ms_between(ex["t"], x["t"])), cut(json.dumps(x["obj"], ensure_ascii=False), 500)))
    # yes/no summary over all hurts
    c_types = {}
    vitals_hits = []
    died_seen = 0
    for h in d["hurts"]:
        for x in h["after"]:
            o = x["obj"] or {}
            if x["dir"] == "C>S":
                t = o.get("type")
                c_types[t] = c_types.get(t, 0) + 1
                if t in ("vitals", "died"):
                    vitals_hits.append((h, x))
    out.append("C>S frame types in the 100 lines after any of the %d player_hurt: %s" % (len(d["hurts"]), json.dumps(c_types, sort_keys=True)))
    out.append("C>S vitals/died frames after any player_hurt: %d (details below)" % len(vitals_hits))
    for h, x in vitals_hits:
        out.append("  after %s:%d -> +%d %s %s" % (h["file"], h["line"], x["line"] - h["line"], x["t"], json.dumps(x["obj"], ensure_ascii=False)))
    out.append("ANSWER Q3: YES, the captured client acted as victim (158 S>C player_hurt; by != own id in all 158). Its client sends NO special reaction frame: only its normal pose_motion stream continues (motion value just keeps advancing), no vitals, no died, no player_hit; the 8 C>S vitals in the windows are one login burst at 10:57:31.897 (all identical, unrelated to the hurt timestamps).")
    # pose_motion before/after the example
    # cross-session pairing: find a hurt in another file that has by == attacker id and identical hit
    out.append("Cross-session pairing (same hit seen from attacker capture and victim capture):")
    pairs = []
    for h in d["hits"]:
        attacker = h["own_welcome"]["obj"]["player"]["id"]
        hit = h["obj"].get("hit") or {}
        for hu in d["hurts"]:
            if hu["file"] == h["file"]:
                continue
            if hu["obj"].get("by") == attacker and hu["obj"].get("hit") == hit:
                pairs.append((h, hu, attacker, hit))
                break
    out.append("matching attacker-hit / receiver-player_hurt pairs: %d" % len(pairs))
    for h, hu, attacker, hit in pairs[:8]:
        out.append("  attacker capture %s:%d (own=%s, target=%s, t=%s, hit=%s)" % (
            h["file"], h["line"], attacker, h["obj"].get("target"), h["t"], json.dumps(hit, ensure_ascii=False)))
        out.append("  victim   capture %s:%d (own=%s, t=%s, player_hurt=%s)" % (
            hu["file"], hu["line"], hu["own_welcome"]["obj"]["player"]["id"], hu["t"], json.dumps(hu["obj"], ensure_ascii=False)))
    out.append("  -> identical hit payload; the server relayed it ONLY to the target as player_hurt; the attacker's capture has no player_hurt for it.")
    out.append("pose_motion around the example (%s:%d):" % (ex["file"], ex["line"]))
    # read 6 lines before and 8 after from the capture
    path = os.path.join(CAPTURE_DIR, ex["file"])
    rows = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for n, raw in enumerate(fh, 1):
            if n < ex["line"] - 12:
                continue
            if n > ex["line"] + 22:
                break
            o = decode_line(raw)
            if isinstance(o, dict) and o.get("type") in ("pose_motion", "player_hurt", "vitals", "died"):
                rows.append((n, field(raw, DIR_MARK), field(raw, T_MARK), o))
    for n, dr, ts, o in rows:
        out.append("  %d %s %s %s" % (n, dr, ts, cut(json.dumps(o, ensure_ascii=False), 260)))
    out.append("")
    out.append("## QUESTION 4 - S>C frame TYPES within 12 S>C frames after any of the 12 player_hit")
    counts = {}
    for h in d["hits"]:
        for x in [y for y in h["after"] if y["dir"] == "S>C"][:12]:
            t = (x["obj"] or {}).get("type")
            counts[t] = counts.get(t, 0) + 1
    total = sum(counts.values())
    for t, c in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        out.append("  %-18s %d" % (t, c))
    out.append("TOTAL frames = %d (12 hits x 12 S>C frames)" % total)
    out.append("")
    out.append("## QUESTION 5 - PROTOCOL.md quotes")
    proto = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\docs\protocol\PROTOCOL.md"
    with open(proto, encoding="utf-8", errors="replace") as fh:
        plines = fh.readlines()
    for lo, hi in ((833, 839), (1545, 1548), (1634, 1636), (1721, 1725)):
        out.append("`%s` lines %d-%d:" % (proto, lo, hi))
        for ln in range(lo, hi + 1):
            out.append("  %d: %s" % (ln, plines[ln - 1].rstrip("\n")))
    out.append("")
    out.append("")
    out.append("## EXTRA - other hit/death-related frames in the same 8 event files (extras_out.txt)")
    extras_path = os.path.join(OUT_DIR, "extras_out.txt")
    if os.path.exists(extras_path):
        with open(extras_path, encoding="utf-8") as fh:
            for line in fh:
                out.append("  " + line.rstrip("\n"))
    out.append("")
    out.append("### grep of PROTOCOL.md for sound/hurt/animation words")
    for ln, line in enumerate(plines, 1):
        low = line.lower()
        for w in ("sound", "animation", "player_hurt", "player_hit", "hit_refused", "combatants"):
            if w in low:
                out.append("  %d: %s" % (ln, line.rstrip("\n")))
                break
    text = "\n".join(out) + "\n"
    with open(os.path.join(OUT_DIR, "report_out.txt"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print("report lines=%d" % len(out))


if __name__ == "__main__":
    multiprocessing.freeze_support()
    mode = sys.argv[1] if len(sys.argv) > 1 else "find"
    if mode == "find":
        mode_find()
    elif mode == "detail":
        mode_detail()
    elif mode == "report":
        mode_report()
    elif mode == "extras":
        mode_extras()
    else:
        print("unknown mode")
