import re

want = {
    "signs", "chests", "furnaces", "vehicles", "ground_items", "hung_pictures",
    "realm_props", "player_heads", "bed_claims", "friends_page", "operator",
    "mob_roles", "clock", "dungeon", "pong", "block_snapshot_cells", "progress",
    "wearing", "shop_state", "name_styles", "poses", "friends", "joined",
}
seen = set()
for l in open(r".\_re\captures\session-20261212-224756.log", encoding="utf-8", errors="replace"):
    m = re.search(r" S>C \d+: (\{.*)", l)
    if not m:
        continue
    t = re.search(r'"type":"([a-z_]+)"', m.group(1))
    if t and t.group(1) in want and t.group(1) not in seen:
        seen.add(t.group(1))
        print(f"--- {t.group(1)}")
        print(m.group(1)[:400])
