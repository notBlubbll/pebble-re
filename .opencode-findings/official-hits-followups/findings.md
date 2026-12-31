# Official server messages after a `player_hit` — capture analysis

Work dir: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\official-hits-followups\`
Captures: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures`
Script: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\.opencode-findings\official-hits-followups\hit_followups.py`
Outputs (same directory): `find_out.txt`, `find.json`, `detail.json`, `extras_out.txt`, `report_out.txt`, `report_stdout.txt`, `report_err.txt`
Protocol notes: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\docs\protocol\PROTOCOL.md`

## Executive summary

- **12 `player_hit` frames exist, all C>S, all sent by the capturing client (capturing client = attacker in 12/12; own id != target in every one).** First is `session-20261213-025903.jsonl:25437` at `2026-12-13T03:14:42.458`.
- **The attacker receives NO hit-report frame back.** Across the next 12 S>C frames of all 12 hits (144 frames), the only hit/hurt-like frame is one unrelated `player_hurt` (`session-20261216-100132.jsonl:154048`, `by` = the opponent, damage 6) while the client's own hit at `:154039` was damage 1. Zero of the 158 received `player_hurt` frames have `by` == the capturing client's own id.
- **The only frame the server sends for a hit is `player_hurt` and it goes to the target (victim) only.** 158 S>C `player_hurt` frames were received across 7 captures, all with `by` != own id; 5 hits can be paired with the victim's capture showing the identical `hit` payload.
- **The victim's client sends no special reaction frame after `player_hurt`**: only its normal `pose_motion` stream continues (the `motion` value keeps advancing frame to frame); no `vitals`, no `died`, no `player_hit`. No `player_slain` or `hit_refused` frame appears in any of the 8 event files.
- **No sound/event frame type exists** in the official server frame catalog or in any capture window; `PROTOCOL.md` has no `sound` frame at all. `block_damage` is block-breaking progress (float 0..1), not player damage.
- **For our server after a `player_hit`: send nothing to the ATTACKER and nothing to BYSTANDERS; send `player_hurt` only to the TARGET/VICTIM** (`realm`, `by`, `hit`). That is the official wire behaviour. A bystander in the captures is never seen receiving a hit frame; the captures cannot show a bystander directly (all captures are participants), but the server frame catalog has no broadcast hit/sound frame and PROTOCOL says "to the target". A sparring dummy will only react if it is the receiver of `player_hurt` (i.e. treated as the victim), not as a bystander.

## Method

- Streamed all 99 non-empty `*.jsonl` files line by line (`encoding="utf-8", errors="replace"`, buffered), never loading a file into memory. Reused the envelope decoding of `C:\Users\User\AppData\Local\Temp\opencode\user-launch\pvp_capture_scan.py`: each line is `{"t": "...", "dir": "C>S"|"S>C"|"P>S", "n": <len>, "b64": "<base64 JSON payload>"}`; payload is decoded with `base64.b64decode` then `json.loads`.
- Pass 1 (`hit_followups.py find`): 99 files, 0 errors, found 12 C>S `player_hit`, 158 S>C `player_hurt`, 266 `welcome` frames.
- Pass 2 (`hit_followups.py detail`): re-read the 8 files containing hits/hurts once each and stored, for every hit, the next 100 lines (includes the next 12 S>C frames) and for every `player_hurt` the next 100 lines, including the last `welcome` before each event (the capturing client's own player id).
- Pass 3 (`hit_followups.py extras`): scanned the same 8 event files for `player_slain`, `death_notice`, `respawned`, `died`, `vitals`, `hit_refused`, `combatants` in either direction.
- Pass 4 (`hit_followups.py report`): rendered this listing, counts, and PROTOCOL.md quotes into `report_out.txt`.
- `dir` offsets are line offsets from the hit/hurt line; `+ms` is the difference of the capture's `t` timestamps. Key fields are the requested subset (`id`, `by`, `hit`, `damage`, `target`, `realm`, `player`, `players`, `position`, `motion`, `motions`, `health`, `dead`, `cause`, `message`), cut at 200 chars. Markers: `V-id` = victim's id string occurs somewhere in the frame JSON; `A-id` = attacker's (own) id occurs somewhere; `damage=...` / `hit.damage=...` = a damage field.

## Full report (verbatim content of `report_out.txt`)

# What the official server sends right after a player_hit (captures)

Source: 99 capture files under `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures` (.jsonl, JSON envelope {t, dir, n, b64}; payload = base64 JSON).
Script: `hit_followups.py` (this directory). Outputs: `find.json`, `detail.json`, `report_out.txt`.
Totals from pass 1 (`find`): files=99 errors=0 player_hit=12 player_hurt=158 welcome=266.

## QUESTION 1 - per player_hit: next 12 S>C frames

### HIT 1: session-20261213-025903.jsonl:25437  dir=C>S  t=2026-12-13T03:14:42.458
decoded (cut 300): {"type": "player_hit", "target": "699f02a3c72938719fdbb771cca92cc7", "hit": {"damage": 4, "from": [716.885, 65.77278, 710.10767], "ranged": true}}
attacker (own welcome player id) = b1fa4218b9051db29b355a396563d9bd (Blubbll); victim = target = 699f02a3c72938719fdbb771cca92cc7; target==own: False
next 12 S>C frames:
  +1  +1ms  poses_moving  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.992,65.0,710.92395],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2711],"yaw":3.616896}],...  [V-id,A-id]
  +2  +54ms  poses_moving  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.992,65.0,710.92395],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2711],"yaw":3.616896}],...  [V-id,A-id]
  +6  +104ms  progress_rejected  {}  [-]
  +7  +109ms  poses_moving  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.992,65.0,710.92395],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.27057],"yaw":3.5348258}...  [V-id,A-id]
  +9  +154ms  poses_moving  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[717.0481,65.0,710.7719],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2705],"yaw":3.277844}],...  [V-id,A-id]
  +12  +205ms  poses_moving  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[717.07495,65.0,710.69714],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2705],"yaw":3.277844}...  [V-id,A-id]
  +13  +249ms  poses_moving  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[717.07495,65.0,710.69714],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2705],"yaw":3.1218538...  [V-id,A-id]
  +16  +289ms  shared_book  {}  [-]
  +17  +310ms  poses_moving  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[717.0809,65.0,710.6806],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2705],"yaw":2.9934673}]...  [V-id,A-id]
  +18  +347ms  poses_moving  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[717.0809,65.0,710.6806],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2705],"yaw":2.9934673}]...  [V-id,A-id]
  +22  +404ms  poses_moving  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[717.08246,65.0,710.6761],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2705],"yaw":2.9797306}...  [V-id,A-id]
  +23  +451ms  poses_moving  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[717.08246,65.0,710.6761],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2705],"yaw":2.9797306}...  [V-id,A-id]

### HIT 2: session-20261213-102929.jsonl:23127  dir=C>S  t=2026-12-13T10:50:40.125
decoded (cut 300): {"type": "player_hit", "target": "8d21e72af592660c9c673d7c9309b057", "hit": {"damage": 4, "from": [175.68237, 67.49211, -3.5097036], "ranged": true}}
attacker (own welcome player id) = b1fa4218b9051db29b355a396563d9bd (Blubbll); victim = target = 8d21e72af592660c9c673d7c9309b057; target==own: False
next 12 S>C frames:
  +1  +10ms  outfits  {"players":[{"id":"828a9b27cd483a5408e9f6750cf2b8c7","outfit":{"look":302554896}}]}  [-]
  +3  +33ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[174.86237,66.0,379.11258],"yaw":3.5289836},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[177.51352,66.0,1.8269694],"yaw":0.36040...  [V-id,A-id]
  +4  +77ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[174.86237,66.0,379.11258],"yaw":3.5289836},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[177.51352,66.0,1.8269694],"yaw":0.36040...  [V-id,A-id]
  +5  +95ms  mob_frame  {"realm":{"kind":"home","owner":"8d21e72af592660c9c673d7c9309b057"}}  [V-id]
  +6  +120ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[174.86237,66.0,379.11258],"yaw":3.5289836},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[177.51352,66.0,1.8269694],"yaw":0.36040...  [V-id,A-id]
  +8  +177ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[174.86237,66.0,379.11258],"yaw":3.5289836},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[177.51352,66.0,1.8269694],"yaw":0.36040...  [V-id,A-id]
  +9  +226ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[174.86237,66.0,379.11258],"yaw":3.5289836},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[177.51352,66.0,1.8269694],"yaw":0.36040...  [V-id,A-id]
  +11  +271ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[174.86237,66.0,379.11258],"yaw":3.5289836},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[177.51352,66.0,1.8269694],"yaw":0.36040...  [V-id,A-id]
  +12  +330ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[174.86237,66.0,379.11258],"yaw":3.5289836},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[177.51352,66.0,1.8269694],"yaw":0.36040...  [V-id,A-id]
  +14  +420ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[174.86237,66.0,379.11258],"yaw":3.5289836},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[177.51352,66.0,1.8269694],"yaw":0.36040...  [V-id,A-id]
  +15  +422ms  mob_frame  {"realm":{"kind":"home","owner":"8d21e72af592660c9c673d7c9309b057"}}  [V-id]
  +17  +440ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[174.86237,66.0,379.11258],"yaw":3.5289836},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[177.51352,66.0,1.8269694],"yaw":0.36040...  [V-id,A-id]

### HIT 3: session-20261213-104500.jsonl:7436  dir=C>S  t=2026-12-13T10:49:28.277
decoded (cut 300): {"type": "player_hit", "target": "b1fa4218b9051db29b355a396563d9bd", "hit": {"damage": 1, "from": [176.28883, 66.0, 3.4724257]}}
attacker (own welcome player id) = 8d21e72af592660c9c673d7c9309b057 (Kaugumm); victim = target = b1fa4218b9051db29b355a396563d9bd; target==own: False
next 12 S>C frames:
  +3  +15ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.299,66.0,3.6731312],"yaw":0.16353035},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +4  +58ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.299,66.0,3.6731312],"yaw":0.16304398},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +5  +98ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.299,66.0,3.6731312],"yaw":0.16304398},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +8  +158ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29788,66.0,3.6602979],"yaw":0.07244682},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.0571...  [V-id,A-id]
  +10  +205ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29788,66.0,3.6602979],"yaw":0.07244682},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.0571...  [V-id,A-id]
  +14  +254ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28883,66.0,3.4724257],"yaw":6.269259},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +15  +297ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28883,66.0,3.4724257],"yaw":6.269259},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +19  +354ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28632,66.0,3.1299503],"yaw":6.258495},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +20  +405ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28632,66.0,3.1299503],"yaw":6.258495},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +23  +453ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28632,66.0,3.1299503],"yaw":6.258495},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +24  +457ms  pong  {}  [-]
  +28  +521ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28993,66.0,2.8100114],"yaw":6.2673287},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.05719...  [V-id,A-id]

### HIT 4: session-20261213-104500.jsonl:7445  dir=C>S  t=2026-12-13T10:49:28.447
decoded (cut 300): {"type": "player_hit", "target": "b1fa4218b9051db29b355a396563d9bd", "hit": {"damage": 1, "from": [176.28877, 66.0, 2.894299]}}
attacker (own welcome player id) = 8d21e72af592660c9c673d7c9309b057 (Kaugumm); victim = target = b1fa4218b9051db29b355a396563d9bd; target==own: False
next 12 S>C frames:
  +1  +35ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29788,66.0,3.6602979],"yaw":0.07244682},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.0571...  [V-id,A-id]
  +5  +84ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28883,66.0,3.4724257],"yaw":6.269259},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +6  +127ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28883,66.0,3.4724257],"yaw":6.269259},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +10  +184ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28632,66.0,3.1299503],"yaw":6.258495},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +11  +235ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28632,66.0,3.1299503],"yaw":6.258495},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +14  +283ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28632,66.0,3.1299503],"yaw":6.258495},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.057194...  [V-id,A-id]
  +15  +287ms  pong  {}  [-]
  +19  +351ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28993,66.0,2.8100114],"yaw":6.2673287},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26826,66.0,1.0156767],"yaw":3.05719...  [V-id,A-id]
  +21  +378ms  styled_chat  {}  [-]
  +22  +388ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28993,66.0,2.8100114],"yaw":6.2673287},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26567,66.24172,0.7059356],"yaw":3.0...  [V-id,A-id]
  +23  +393ms  shared_book  {}  [-]
  +24  +438ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29195,66.0,2.6748967],"yaw":6.269274},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26567,66.24172,0.7059356],"yaw":3.05...  [V-id,A-id]

### HIT 5: session-20261213-104500.jsonl:7465  dir=C>S  t=2026-12-13T10:49:28.808
decoded (cut 300): {"type": "player_hit", "target": "b1fa4218b9051db29b355a396563d9bd", "hit": {"damage": 1, "from": [176.29285, 66.0, 2.618669]}}
attacker (own welcome player id) = 8d21e72af592660c9c673d7c9309b057 (Kaugumm); victim = target = b1fa4218b9051db29b355a396563d9bd; target==own: False
next 12 S>C frames:
  +1  +17ms  styled_chat  {}  [-]
  +2  +27ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.28993,66.0,2.8100114],"yaw":6.2673287},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26567,66.24172,0.7059356],"yaw":3.0...  [V-id,A-id]
  +3  +32ms  shared_book  {}  [-]
  +4  +77ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29195,66.0,2.6748967],"yaw":6.269274},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26567,66.24172,0.7059356],"yaw":3.05...  [V-id,A-id]
  +7  +124ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29195,66.0,2.6748967],"yaw":6.269274},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26567,66.24172,0.7059356],"yaw":3.05...  [V-id,A-id]
  +8  +157ms  outfits  {"players":[{"id":"b1fa4218b9051db29b355a396563d9bd","outfit":{"armor":[{"id":559},{},{},{}],"shield":{"id":495},"shield_out":true,"look":1078593793}}]}  [V-id]
  +10  +203ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29263,66.0,2.632285],"yaw":6.270141},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.26093,66.29802,0.13951671],"yaw":3.05...  [V-id,A-id]
  +11  +217ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29282,66.0,2.6202412],"yaw":6.27019},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.25876,66.120125,383.8808],"yaw":3.057...  [V-id,A-id]
  +13  +274ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29282,66.0,2.6202412],"yaw":6.27019},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.25876,66.120125,383.8808],"yaw":3.057...  [V-id,A-id]
  +15  +323ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29286,66.0,2.6170173],"yaw":6.2701917},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.25876,66.120125,383.8808],"yaw":3.0...  [V-id,A-id]
  +17  +378ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29286,66.0,2.6170173],"yaw":6.2701917},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.25626,66.0,383.5812],"yaw":3.057194...  [V-id,A-id]
  +21  +427ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.29286,66.0,2.6164618],"yaw":6.2701917},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[176.25626,66.0,383.5812],"yaw":3.057194...  [V-id,A-id]

### HIT 6: session-20261213-104500.jsonl:11350  dir=C>S  t=2026-12-13T10:50:54.033
decoded (cut 300): {"type": "player_hit", "target": "b1fa4218b9051db29b355a396563d9bd", "hit": {"damage": 1, "from": [176.10954, 66.0, 380.00528]}}
attacker (own welcome player id) = 8d21e72af592660c9c673d7c9309b057 (Kaugumm); victim = target = b1fa4218b9051db29b355a396563d9bd; target==own: False
next 12 S>C frames:
  +1  +11ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.11455,66.0,380.00455],"yaw":0.6131253},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[175.43205,66.0,378.76657],"yaw":2.86228...  [V-id,A-id]
  +3  +63ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.11055,66.0,380.00516],"yaw":0.59298944},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[175.43205,66.0,378.76657],"yaw":2.8622...  [V-id,A-id]
  +6  +105ms  outfits  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","outfit":{"armor":[{"id":281,"trim":2282452370,"mat":58646},{"id":282,"trim":3568828947,"mat":617},{"id":283,"trim":2923099622,"mat":617},{"id":284...  [-]
  +7  +112ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.10977,66.0,380.00528],"yaw":0.5920491},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[175.43205,66.0,378.76657],"yaw":2.86228...  [V-id,A-id]
  +8  +114ms  outfits  {"players":[{"id":"699f02a3c72938719fdbb771cca92cc7","outfit":{"armor":[{"id":281,"trim":2282452370,"mat":58646},{"id":282,"trim":3568828947,"mat":617},{"id":283,"trim":2923099622,"mat":617},{"id":284...  [-]
  +9  +123ms  outfits  {"players":[{"id":"d895c6cb78f28b58f22334fdf04dbfd8","outfit":{"held":{"id":188},"look":558531678}}]}  [-]
  +11  +150ms  outfits  {"players":[{"id":"0a586a78730959461dadf5c8f95f7536","outfit":{"armor":[{"id":281},{"id":282},{"id":283},{"id":284}],"look":244187206}}]}  [-]
  +12  +155ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.10977,66.0,380.00528],"yaw":0.5920491},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[175.43205,66.0,378.76657],"yaw":2.86228...  [V-id,A-id]
  +15  +190ms  outfits  {"players":[{"id":"5aeae21179cb8e0cc4046610598ff9cb","outfit":{"held":{"id":352,"mat":2605},"armor":[{"id":558,"trim":2369361443},{"id":282,"trim":3679651478},{"id":283,"trim":3256074594,"mat":619},{"...  [-]
  +16  +197ms  outfits  {"players":[{"id":"5aeae21179cb8e0cc4046610598ff9cb","outfit":{"held":{"id":350,"mat":438},"armor":[{"id":558,"trim":2369361443},{"id":282,"trim":3679651478},{"id":283,"trim":3256074594,"mat":619},{"i...  [-]
  +17  +210ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.10957,66.0,380.00528],"yaw":0.5919881},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[175.43205,66.0,378.76657],"yaw":2.86228...  [V-id,A-id]
  +19  +256ms  poses_moving  {"players":[{"id":"8d21e72af592660c9c673d7c9309b057","position":[176.10957,66.0,380.00528],"yaw":0.5919881},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[175.43205,66.0,378.76657],"yaw":2.86228...  [V-id,A-id]

### HIT 7: session-20261216-022951.jsonl:20602  dir=C>S  t=2026-12-16T02:37:40.421
decoded (cut 300): {"type": "player_hit", "target": "3fed75ef36e82a2e83a25ce48e335965", "hit": {"damage": 3, "from": [684.9011, 58.46321, 726.07446], "ranged": true}}
attacker (own welcome player id) = b8188d31e57ef9691914e9c8cee7b63c (femboi); victim = target = 3fed75ef36e82a2e83a25ce48e335965; target==own: False
next 12 S>C frames:
  +1  +11ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62f9b7b40c3ba"}}  [-]
  +2  +16ms  poses_moving  {"players":[{"id":"3fed75ef36e82a2e83a25ce48e335965","position":[685.7537,58.0,727.365],"yaw":0.22908878},{"id":"877c2d4dfafbaeb3f4e37c2b1f92b42d","position":[1149.2433,84.0,1117.9731],"yaw":2.9575644...  [V-id,A-id]
  +4  +72ms  poses_moving  {"players":[{"id":"3fed75ef36e82a2e83a25ce48e335965","position":[685.7537,58.0,727.365],"yaw":0.23382759},{"id":"877c2d4dfafbaeb3f4e37c2b1f92b42d","position":[1149.2433,84.0,1117.9731],"yaw":2.9575644...  [V-id,A-id]
  +5  +114ms  poses_moving  {"players":[{"id":"3fed75ef36e82a2e83a25ce48e335965","position":[685.7537,58.0,727.365],"yaw":0.23382759},{"id":"877c2d4dfafbaeb3f4e37c2b1f92b42d","position":[1149.2433,84.0,1117.9731],"yaw":2.9575644...  [V-id,A-id]
  +7  +166ms  portal_opened  {"player":"877c2d4dfafbaeb3f4e37c2b1f92b42d"}  [-]
  +8  +167ms  portal_lead  {"id":105,"player":"877c2d4dfafbaeb3f4e37c2b1f92b42d"}  [-]
  +9  +168ms  poses_moving  {"players":[{"id":"3fed75ef36e82a2e83a25ce48e335965","position":[685.7537,58.0,727.365],"yaw":0.2342391},{"id":"877c2d4dfafbaeb3f4e37c2b1f92b42d","position":[1148.9749,84.0,1117.5555],"yaw":3.1970215}...  [V-id,A-id]
  +12  +221ms  poses_moving  {"players":[{"id":"3fed75ef36e82a2e83a25ce48e335965","position":[685.7537,58.0,727.365],"yaw":0.2342391},{"id":"877c2d4dfafbaeb3f4e37c2b1f92b42d","position":[1148.7367,84.0,1117.2916],"yaw":3.329238},...  [V-id,A-id]
  +14  +263ms  poses_moving  {"players":[{"id":"3fed75ef36e82a2e83a25ce48e335965","position":[685.7537,58.0,727.365],"yaw":0.24784899},{"id":"877c2d4dfafbaeb3f4e37c2b1f92b42d","position":[1148.7367,84.0,1117.2916],"yaw":3.329238}...  [V-id,A-id]
  +15  +272ms  portal_closed  {"id":105,"player":"877c2d4dfafbaeb3f4e37c2b1f92b42d"}  [-]
  +16  +273ms  portal_opened  {"player":"3fed75ef36e82a2e83a25ce48e335965"}  [V-id]
  +17  +274ms  portal_closed  {"id":1152921504606847081,"player":"3fed75ef36e82a2e83a25ce48e335965"}  [V-id]

### HIT 8: session-20261216-100132.jsonl:152557  dir=C>S  t=2026-12-16T10:57:17.541
decoded (cut 300): {"type": "player_hit", "target": "26c0c261a2074ae471c21e7714e5f8a1", "hit": {"damage": 1, "from": [648.99695, 57.120136, 791.5538]}}
attacker (own welcome player id) = b8188d31e57ef9691914e9c8cee7b63c (femboi); victim = target = 26c0c261a2074ae471c21e7714e5f8a1; target==own: False
next 12 S>C frames:
  +1  +33ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[651.6915,57.0,792.14984],"yaw":1.3930674},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[654.651,57.0,792.9201],"yaw":1.6964108},...  [V-id,A-id]
  +2  +34ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +3  +70ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +4  +71ms  painting_shared  {}  [-]
  +5  +72ms  painting_shared  {}  [-]
  +6  +73ms  painting_shared  {}  [-]
  +7  +82ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[651.6915,57.0,792.14984],"yaw":1.3930674},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[654.651,57.0,792.9201],"yaw":1.6964108},...  [V-id,A-id]
  +9  +122ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +10  +126ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[651.6915,57.0,792.14984],"yaw":1.3930674},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[654.651,57.0,792.9201],"yaw":1.6964108},...  [V-id,A-id]
  +11  +164ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +12  +176ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[651.6915,57.0,792.14984],"yaw":1.3930674},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[654.651,57.0,792.9201],"yaw":1.6964108},...  [V-id,A-id]
  +14  +232ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]

### HIT 9: session-20261216-100132.jsonl:154039  dir=C>S  t=2026-12-16T10:57:41.629
decoded (cut 300): {"type": "player_hit", "target": "26c0c261a2074ae471c21e7714e5f8a1", "hit": {"damage": 1, "from": [653.7083, 57.0, 794.3253]}}
attacker (own welcome player id) = b8188d31e57ef9691914e9c8cee7b63c (femboi); victim = target = 26c0c261a2074ae471c21e7714e5f8a1; target==own: False
next 12 S>C frames:
  +1  +23ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +2  +67ms  block_damage  {"damage":0.2358025,"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [damage=0.2358025]
  +3  +68ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +5  +93ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[652.0986,57.771477,795.8728],"yaw":5.53163},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[659.05786,57.0,795.2862],"yaw":6.05268...  [V-id,A-id]
  +6  +138ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +7  +144ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[652.0986,57.771477,795.8728],"yaw":5.53163},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[659.0698,57.0,795.2248],"yaw":6.029635...  [V-id,A-id]
  +8  +172ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +9  +173ms  player_hurt  {"by":"26c0c261a2074ae471c21e7714e5f8a1","hit":{"damage":6,"from":[652.1006,58.091362,795.87494]},"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [V-id,hit.damage=6]
  +10  +187ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[652.1001,58.044815,795.8743],"yaw":5.548419},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[659.0698,57.0,795.2248],"yaw":6.02963...  [V-id,A-id]
  +11  +238ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[652.1001,58.044815,795.8743],"yaw":5.548419},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[659.0724,57.0,795.2113],"yaw":6.02502...  [V-id,A-id]
  +12  +264ms  progress_saved  {}  [-]
  +14  +265ms  block_damage  {"damage":0.5441319,"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [damage=0.5441319]

### HIT 10: session-20261216-100132.jsonl:154561  dir=C>S  t=2026-12-16T10:57:49.998
decoded (cut 300): {"type": "player_hit", "target": "26c0c261a2074ae471c21e7714e5f8a1", "hit": {"damage": 3, "from": [650.04315, 58.59307, 792.4925], "ranged": true}}
attacker (own welcome player id) = b8188d31e57ef9691914e9c8cee7b63c (femboi); victim = target = 26c0c261a2074ae471c21e7714e5f8a1; target==own: False
next 12 S>C frames:
  +2  +27ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[648.6595,57.0,791.9019],"yaw":1.2883372},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[659.7684,59.398045,789.6185],"yaw":0.9634...  [V-id,A-id]
  +3  +69ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[648.6595,57.0,791.9019],"yaw":1.2883372},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[659.7684,59.398045,789.6185],"yaw":0.9634...  [V-id,A-id]
  +5  +126ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[648.6595,57.0,791.9019],"yaw":1.2883372},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[661.2923,59.75755,787.8967],"yaw":1.12938...  [V-id,A-id]
  +6  +127ms  clock  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +7  +158ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +8  +159ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +9  +160ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +10  +161ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +11  +162ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +12  +162ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +13  +163ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +14  +164ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]

### HIT 11: session-20261216-100132.jsonl:157297  dir=C>S  t=2026-12-16T10:58:38.445
decoded (cut 300): {"type": "player_hit", "target": "26c0c261a2074ae471c21e7714e5f8a1", "hit": {"damage": 1, "from": [664.097, 58.0, 797.3427]}}
attacker (own welcome player id) = b8188d31e57ef9691914e9c8cee7b63c (femboi); victim = target = 26c0c261a2074ae471c21e7714e5f8a1; target==own: False
next 12 S>C frames:
  +1  +20ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[663.5433,58.0,795.86816],"yaw":3.4669328},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[650.56775,57.0,794.48627],"yaw":4.725039...  [V-id,A-id]
  +3  +27ms  clock  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +4  +52ms  block_damage  {"damage":0.17813037,"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [damage=0.17813037]
  +5  +73ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +6  +74ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[663.5433,58.0,795.86816],"yaw":3.4669328},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[650.56775,57.0,794.48627],"yaw":4.725039...  [V-id,A-id]
  +8  +127ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[663.5433,58.0,795.86816],"yaw":3.4669328},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[650.56775,57.0,794.48627],"yaw":4.725039...  [V-id,A-id]
  +9  +171ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +10  +179ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[663.5433,58.0,795.86816],"yaw":3.4669328},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[650.56775,57.0,794.48627],"yaw":4.725039...  [V-id,A-id]
  +12  +222ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[663.5433,58.0,795.86816],"yaw":3.4669328},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[650.72144,57.0,794.48456],"yaw":4.729649...  [V-id,A-id]
  +13  +251ms  block_damage  {"damage":0.48190993,"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [damage=0.48190993]
  +14  +269ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +15  +273ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[663.5433,58.0,795.86816],"yaw":3.4669328},{"id":"459e4f13b3df5e88c08571ba02d212ed","position":[650.9936,57.0,794.4803],"yaw":4.729649},...  [V-id,A-id]

### HIT 12: session-20261216-100132.jsonl:160258  dir=C>S  t=2026-12-16T10:59:31.747
decoded (cut 300): {"type": "player_hit", "target": "26c0c261a2074ae471c21e7714e5f8a1", "hit": {"damage": 1, "from": [650.7964, 58.0, 796.01495]}}
attacker (own welcome player id) = b8188d31e57ef9691914e9c8cee7b63c (femboi); victim = target = 26c0c261a2074ae471c21e7714e5f8a1; target==own: False
next 12 S>C frames:
  +1  +31ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +2  +41ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[653.616,57.0,795.62775],"yaw":3.2778568},{"id":"b8188d31e57ef9691914e9c8cee7b63c","position":[650.7964,58.0,796.01495],"yaw":5.186356}]...  [V-id,A-id]
  +4  +81ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[653.616,57.0,795.62775],"yaw":3.2778568},{"id":"b8188d31e57ef9691914e9c8cee7b63c","position":[650.7964,58.0,796.01495],"yaw":5.157418}]...  [V-id,A-id]
  +5  +101ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +6  +131ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +7  +137ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[653.8354,57.0,795.8872],"yaw":3.252673},{"id":"b8188d31e57ef9691914e9c8cee7b63c","position":[650.7964,58.0,796.01495],"yaw":5.157418}],...  [V-id,A-id]
  +8  +185ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +9  +197ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[653.8354,57.0,795.8872],"yaw":3.252673},{"id":"b8188d31e57ef9691914e9c8cee7b63c","position":[650.7964,58.0,796.01495],"yaw":5.0815234}]...  [V-id,A-id]
  +11  +240ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[653.9484,57.0,796.2556],"yaw":3.1687267},{"id":"b8188d31e57ef9691914e9c8cee7b63c","position":[650.7964,58.0,796.01495],"yaw":5.0815234}...  [V-id,A-id]
  +12  +241ms  clock  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +13  +241ms  mob_frame  {"realm":{"kind":"dimension","key":"book-b3e62fe2fa6910d5"}}  [-]
  +14  +281ms  poses_moving  {"players":[{"id":"26c0c261a2074ae471c21e7714e5f8a1","position":[653.9484,57.0,796.2556],"yaw":3.1687267},{"id":"b8188d31e57ef9691914e9c8cee7b63c","position":[650.7964,58.0,796.01495],"yaw":5.056479}]...  [V-id,A-id]

## QUESTION 2 - is the captured client the attacker and does it get a hit-report frame back?
all 12 captures are C>S and own id != target: True
total S>C player_hurt received across captures: 158; of those with by == own id (i.e. the client being the attacker of a hurt it received): 0
S>C hit/hurt/sound/event-like frames in the 100-line window after any of the 12 hits: 1
  session-20261216-100132.jsonl:154039 -> +9 2026-12-16T10:57:41.802 {"type": "player_hurt", "realm": {"kind": "dimension", "key": "book-b3e62fe2fa6910d5"}, "by": "26c0c261a2074ae471c21e7714e5f8a1", "hit": {"damage": 6, "from": [652.1006, 58.091362, 795.87494]}}
ANSWER Q2: YES, the capturing client is the attacker in all 12 hits (every hit is C>S and own id != target). NO echo: the official server sends the attacker no player_hurt/hit/hurt/sound/event frame in reply; the only player_hurt in any 100-line window after any hit is the opponent's counter-hit on the captured client (session-20261216-100132.jsonl:154048, by 26c0c261..., damage 6, while the client's own hit at :154039 was damage 1). No frame type in the official server catalog is a sound or hit-event frame.
Examples (decoded JSON cut to 700):

Example [first S>C frame after hit 1]: session-20261213-025903.jsonl:25438  t=2026-12-13T03:14:42.459
hit at session-20261213-025903.jsonl:25437: {"type": "player_hit", "target": "699f02a3c72938719fdbb771cca92cc7", "hit": {"damage": 4, "from": [716.885, 65.77278, 710.10767], "ranged": true}}
received frame: {"type": "poses_moving", "players": [{"id": "699f02a3c72938719fdbb771cca92cc7", "position": [716.992, 65.0, 710.92395], "yaw": 0.24682188}, {"id": "b1fa4218b9051db29b355a396563d9bd", "position": [716.514, 65.0, 706.2711], "yaw": 3.616896}], "motions": [6726478093372751914, 18367931124387545089]}

Example [block_damage after hit]: session-20261216-100132.jsonl:154041  t=2026-12-16T10:57:41.696
hit at session-20261216-100132.jsonl:154039: {"type": "player_hit", "target": "26c0c261a2074ae471c21e7714e5f8a1", "hit": {"damage": 1, "from": [653.7083, 57.0, 794.3253]}}
received frame: {"type": "block_damage", "realm": {"kind": "dimension", "key": "book-b3e62fe2fa6910d5"}, "at": [659, 57, 793], "state": 4893, "damage": 0.2358025, "breaker": null}

Example [the only hit/hurt-like S>C frame in any 100-line window after a hit]: session-20261216-100132.jsonl:154048  t=2026-12-16T10:57:41.802
hit at session-20261216-100132.jsonl:154039: {"type": "player_hit", "target": "26c0c261a2074ae471c21e7714e5f8a1", "hit": {"damage": 1, "from": [653.7083, 57.0, 794.3253]}}
received frame: {"type": "player_hurt", "realm": {"kind": "dimension", "key": "book-b3e62fe2fa6910d5"}, "by": "26c0c261a2074ae471c21e7714e5f8a1", "hit": {"damage": 6, "from": [652.1006, 58.091362, 795.87494]}}

Example [outfits after hit]: session-20261213-104500.jsonl:7473  t=2026-12-13T10:49:28.965
hit at session-20261213-104500.jsonl:7445: {"type": "player_hit", "target": "b1fa4218b9051db29b355a396563d9bd", "hit": {"damage": 1, "from": [176.28877, 66.0, 2.894299]}}
received frame: {"type": "outfits", "players": [{"id": "b1fa4218b9051db29b355a396563d9bd", "outfit": {"armor": [{"id": 559}, {}, {}, {}], "shield": {"id": 495}, "shield_out": true, "look": 1078593793}}]}

## QUESTION 3 - player_hurt received by the captured client (acting as victim)
Total S>C player_hurt received: 158 across ['session-20261213-025903.jsonl', 'session-20261213-102929.jsonl', 'session-20261213-104500.jsonl', 'session-20261215-022442.jsonl', 'session-20261215-041354.jsonl', 'session-20261216-100132.jsonl', 'session-20261218-101526.jsonl']
Example: session-20261213-102929.jsonl:19312 dir=S>C t=2026-12-13T10:49:28.490
own welcome: {"type": "welcome", "version": 4, "player": {"id": "b1fa4218b9051db29b355a396563d9bd", "name": "Blubbll", "realm": {"kind": "hall"}}, "reconnect": "6183167d383c2c9a6327b590eb26a2c190dc66ba525d4349ce60537f09b793b9", "home_seed": 10090746429497901987, "home_terrain": 8, "mirror": false}
player_hurt FULL: {"type": "player_hurt", "realm": {"kind": "home", "owner": "8d21e72af592660c9c673d7c9309b057"}, "by": "8d21e72af592660c9c673d7c9309b057", "hit": {"damage": 1, "from": [176.28883, 66.0, 3.4724257]}}
the 6 frames after it (all directions, verbatim decoded):
  +1 S>C +1ms {"type": "mob_frame", "realm": {"kind": "home", "owner": "8d21e72af592660c9c673d7c9309b057"}, "frame": {"t": 151616, "mobs": "+MK9lwgGAf/KrAHYPf4nyo2AgJEIBjgEEFjIAY/6hNEPAADeBAAAAAAAyAEAjQGOAQA", "town": true}, "notes": []}
  +2 C>S +41ms {"type": "pose_motion", "position": [176.26826, 66.0, 1.0156767], "yaw": -3.2259915, "motion": 11970004859612954624}
  +3 S>C +42ms {"type": "poses_moving", "players": [{"id": "8d21e72af592660c9c673d7c9309b057", "position": [176.28883, 66.0, 3.4724257], "yaw": 6.269259}, {"id": "b1fa4218b9051db29b355a396563d9bd", "position": [176.26826, 66.0, 1.0156767], "yaw": 3.057194}], "motions": [10319998546135416834, 11913991339247534080]}
  +4 S>C +86ms {"type": "poses_moving", "players": [{"id": "8d21e72af592660c9c673d7c9309b057", "position": [176.28883, 66.0, 3.4724257], "yaw": 6.269259}, {"id": "b1fa4218b9051db29b355a396563d9bd", "position": [176.26826, 66.0, 1.0156767], "yaw": 3.057194}], "motions": [10319998546135416834, 11913991339247534080]}
  +5 C>S +105ms {"type": "pose_motion", "position": [176.26567, 66.24172, 0.7059356], "yaw": -3.2259915, "motion": 11988586674841845760}
  +6 S>C +125ms {"type": "shared_book", "book": {"seal": [228, 217, 149, 43, 145, 113, 85, 196, 7, 226, 145, 177, 44, 108, 29, 104], "destination": {"key": "book-b3e62f30e19bbaad", "title": "dawdawdqe2132wq", "seed": 12963100464422566573, "terrain": 8}, "author": "AnOrdinaryLime", "pages": ["dawdawdqe2132wq"]}}
C>S frame types in the 100 lines after any of the 158 player_hurt: {"channel_chat": 9, "clock": 79, "drop_ground_item": 17, "edit_blocks": 58, "edit_hung_picture": 18, "get_auction": 15, "get_paintings": 9, "get_shared_books": 19, "living_mobs": 46, "milestone": 8, "mob_frame": 868, "open_live_chest": 8, "outfit": 4, "peek_realm": 14, "ping": 67, "player_hit": 8, "portal_closed": 4, "portal_opened": 4, "pose_motion": 3197, "release_ground_items": 13, "save_progress": 303, "settle_ground_item": 16, "shut_live_chest": 8, "take_ground_item": 13, "vitals": 8, "watch_realms": 90}
C>S vitals/died frames after any player_hurt: 8 (details below)
  after session-20261216-100132.jsonl:153331 -> +78 2026-12-16T10:57:31.897 {"type": "vitals", "dead": false, "night": false, "placed": 1}
  after session-20261216-100132.jsonl:153339 -> +70 2026-12-16T10:57:31.897 {"type": "vitals", "dead": false, "night": false, "placed": 1}
  after session-20261216-100132.jsonl:153346 -> +63 2026-12-16T10:57:31.897 {"type": "vitals", "dead": false, "night": false, "placed": 1}
  after session-20261216-100132.jsonl:153351 -> +58 2026-12-16T10:57:31.897 {"type": "vitals", "dead": false, "night": false, "placed": 1}
  after session-20261216-100132.jsonl:153382 -> +27 2026-12-16T10:57:31.897 {"type": "vitals", "dead": false, "night": false, "placed": 1}
  after session-20261216-100132.jsonl:153385 -> +24 2026-12-16T10:57:31.897 {"type": "vitals", "dead": false, "night": false, "placed": 1}
  after session-20261216-100132.jsonl:153388 -> +21 2026-12-16T10:57:31.897 {"type": "vitals", "dead": false, "night": false, "placed": 1}
  after session-20261216-100132.jsonl:153400 -> +9 2026-12-16T10:57:31.897 {"type": "vitals", "dead": false, "night": false, "placed": 1}
ANSWER Q3: YES, the captured client acted as victim (158 S>C player_hurt; by != own id in all 158). Its client sends NO special reaction frame: only its normal pose_motion stream continues (motion value just keeps advancing), no vitals, no died, no player_hit; the 8 C>S vitals in the windows are one login burst at 10:57:31.897 (all identical, unrelated to the hurt timestamps).
Cross-session pairing (same hit seen from attacker capture and victim capture):
matching attacker-hit / receiver-player_hurt pairs: 5
  attacker capture session-20261213-102929.jsonl:23127 (own=b1fa4218b9051db29b355a396563d9bd, target=8d21e72af592660c9c673d7c9309b057, t=2026-12-13T10:50:40.125, hit={"damage": 4, "from": [175.68237, 67.49211, -3.5097036], "ranged": true})
  victim   capture session-20261213-104500.jsonl:10835 (own=8d21e72af592660c9c673d7c9309b057, t=2026-12-13T10:50:40.334, player_hurt={"type": "player_hurt", "realm": {"kind": "home", "owner": "8d21e72af592660c9c673d7c9309b057"}, "by": "b1fa4218b9051db29b355a396563d9bd", "hit": {"damage": 4, "from": [175.68237, 67.49211, -3.5097036], "ranged": true}})
  attacker capture session-20261213-104500.jsonl:7436 (own=8d21e72af592660c9c673d7c9309b057, target=b1fa4218b9051db29b355a396563d9bd, t=2026-12-13T10:49:28.277, hit={"damage": 1, "from": [176.28883, 66.0, 3.4724257]})
  victim   capture session-20261213-102929.jsonl:19312 (own=b1fa4218b9051db29b355a396563d9bd, t=2026-12-13T10:49:28.490, player_hurt={"type": "player_hurt", "realm": {"kind": "home", "owner": "8d21e72af592660c9c673d7c9309b057"}, "by": "8d21e72af592660c9c673d7c9309b057", "hit": {"damage": 1, "from": [176.28883, 66.0, 3.4724257]}})
  attacker capture session-20261213-104500.jsonl:7445 (own=8d21e72af592660c9c673d7c9309b057, target=b1fa4218b9051db29b355a396563d9bd, t=2026-12-13T10:49:28.447, hit={"damage": 1, "from": [176.28877, 66.0, 2.894299]})
  victim   capture session-20261213-102929.jsonl:19321 (own=b1fa4218b9051db29b355a396563d9bd, t=2026-12-13T10:49:28.667, player_hurt={"type": "player_hurt", "realm": {"kind": "home", "owner": "8d21e72af592660c9c673d7c9309b057"}, "by": "8d21e72af592660c9c673d7c9309b057", "hit": {"damage": 1, "from": [176.28877, 66.0, 2.894299]}})
  attacker capture session-20261213-104500.jsonl:7465 (own=8d21e72af592660c9c673d7c9309b057, target=b1fa4218b9051db29b355a396563d9bd, t=2026-12-13T10:49:28.808, hit={"damage": 1, "from": [176.29285, 66.0, 2.618669]})
  victim   capture session-20261213-102929.jsonl:19338 (own=b1fa4218b9051db29b355a396563d9bd, t=2026-12-13T10:49:29.018, player_hurt={"type": "player_hurt", "realm": {"kind": "home", "owner": "8d21e72af592660c9c673d7c9309b057"}, "by": "8d21e72af592660c9c673d7c9309b057", "hit": {"damage": 1, "from": [176.29285, 66.0, 2.618669]}})
  attacker capture session-20261213-104500.jsonl:11350 (own=8d21e72af592660c9c673d7c9309b057, target=b1fa4218b9051db29b355a396563d9bd, t=2026-12-13T10:50:54.033, hit={"damage": 1, "from": [176.10954, 66.0, 380.00528]})
  victim   capture session-20261213-102929.jsonl:23715 (own=b1fa4218b9051db29b355a396563d9bd, t=2026-12-13T10:50:54.233, player_hurt={"type": "player_hurt", "realm": {"kind": "home", "owner": "8d21e72af592660c9c673d7c9309b057"}, "by": "8d21e72af592660c9c673d7c9309b057", "hit": {"damage": 1, "from": [176.10954, 66.0, 380.00528]}})
  -> identical hit payload; the server relayed it ONLY to the target as player_hurt; the attacker's capture has no player_hurt for it.
pose_motion around the example (session-20261213-102929.jsonl:19312):
  19303 C>S 2026-12-13T10:49:28.331 {"type": "pose_motion", "position": [176.26826, 66.0, 1.0156767], "yaw": -3.2259915, "motion": 11913991339247534080}
  19307 C>S 2026-12-13T10:49:28.394 {"type": "pose_motion", "position": [176.26826, 66.0, 1.0156767], "yaw": -3.2259915, "motion": 11932568687710437376}
  19312 S>C 2026-12-13T10:49:28.490 {"type": "player_hurt", "realm": {"kind": "home", "owner": "8d21e72af592660c9c673d7c9309b057"}, "by": "8d21e72af592660c9c673d7c9309b057", "hit": {"damage": 1, "from": [176.28883, 66.0, 3.4724257]}}
  19314 C>S 2026-12-13T10:49:28.531 {"type": "pose_motion", "position": [176.26826, 66.0, 1.0156767], "yaw": -3.2259915, "motion": 11970004859612954624}
  19317 C>S 2026-12-13T10:49:28.595 {"type": "pose_motion", "position": [176.26567, 66.24172, 0.7059356], "yaw": -3.2259915, "motion": 11988586674841845760}
  19321 S>C 2026-12-13T10:49:28.667 {"type": "player_hurt", "realm": {"kind": "home", "owner": "8d21e72af592660c9c673d7c9309b057"}, "by": "8d21e72af592660c9c673d7c9309b057", "hit": {"damage": 1, "from": [176.28877, 66.0, 2.894299]}}
  19326 C>S 2026-12-13T10:49:28.733 {"type": "pose_motion", "position": [176.26093, 66.29802, 0.13951671], "yaw": -3.2259915, "motion": 12026022846744363008}
  19328 C>S 2026-12-13T10:49:28.795 {"type": "pose_motion", "position": [176.25876, 66.120125, 383.8808], "yaw": -3.2259915, "motion": 12044881670183976960}
  19334 C>S 2026-12-13T10:49:28.983 {"type": "pose_motion", "position": [176.25626, 66.0, 383.5812], "yaw": -3.2259915, "motion": 12082313444039983104}

## QUESTION 4 - S>C frame TYPES within 12 S>C frames after any of the 12 player_hit
  poses_moving       83
  mob_frame          28
  outfits            8
  block_damage       4
  clock              3
  painting_shared    3
  shared_book        3
  pong               2
  portal_closed      2
  portal_opened      2
  styled_chat        2
  player_hurt        1
  portal_lead        1
  progress_rejected  1
  progress_saved     1
TOTAL frames = 144 (12 hits x 12 S>C frames)

## QUESTION 5 - PROTOCOL.md quotes
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\docs\protocol\PROTOCOL.md` lines 833-839:
  833: Same-realm PvP hit relay is enabled by default (`PEBBLE_PVP=0` disables it).
  834: `player_hit` is relayed immediately as `player_hurt` to the target with
  835: `realm`, `by`, and the validated `hit` payload (`damage`, `from`, optional
  836: `ranged` and `effect`), with no fixed per-attacker cooldown. The last attacker
  837: is credited with `player_slain` when the target reports `died` (both
  838: `victim` and `by` are player-info objects `{id,name,realm}`, not raw ids),
  839: and hits on a dead or cross-realm target are ignored until `respawned`.
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\docs\protocol\PROTOCOL.md` lines 1545-1548:
  1545: death_notice friend_added friend_removed teleported poses poses_moving outfits
  1546: watched_poses blast_wave pong error update_required operator operator_changed
  1547: moderated game_mode mob_roles player_hurt player_slain dungeon_prize ground_items
  1548: ground_news ground_dropped ground_taken hung_pictures hung_picture_changed
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\docs\protocol\PROTOCOL.md` lines 1634-1636:
  1634: dimension_outline portal_stroke portal_opened portal_closed portal_lead mob_roles
  1635: mob_snapshot mob_hit mob_notes player_hurt combatants hit_refused player_slain shots
  1636: mob_frame folk_buy mob_bottle dungeon dungeon_prize clock ground_items
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\docs\protocol\PROTOCOL.md` lines 1721-1725:
  1721: `milestone`, `milestone_detail` and `vitals` are one-way notifications: all
  1722: captured examples are C>S only (`{"type":"milestone","stage":"got_control"}`,
  1723: `{"type":"vitals","dead":false,"night":false,"placed":0}`,
  1724: `{"type":"milestone_detail","stage":"first_death","detail":"void"}`) with no
  1725: server reply of those names anywhere in the 105 official session captures.


## EXTRA - other hit/death-related frames in the same 8 event files (extras_out.txt)
  player_slain: count=0 in the 8 event files
  death_notice: count=2 in the 8 event files
    session-20261215-041354.jsonl:111076 [S>C] 2026-12-15T04:57:00.502 {"type": "death_notice", "victim": {"id": "20130eadd650e9b0927e598606b297bf", "name": "sdkfjkdasjflkaefadsfs", "realm": {"kind": "home", "owner": "20130eadd650e9b0927e598606b297bf"}}, "cause": "jelly"}
    session-20261215-041354.jsonl:122653 [S>C] 2026-12-15T05:00:37.908 {"type": "death_notice", "victim": {"id": "20130eadd650e9b0927e598606b297bf", "name": "sdkfjkdasjflkaefadsfs", "realm": {"kind": "home", "owner": "20130eadd650e9b0927e598606b297bf"}}, "cause": "skeleton"}
  respawned: count=1 in the 8 event files
    session-20261213-025903.jsonl:4574 [C>S] 2026-12-13T03:01:36.234 {"type": "respawned"}
  died: count=1 in the 8 event files
    session-20261213-025903.jsonl:4470 [C>S] 2026-12-13T03:01:33.850 {"type": "died", "cause": "fall"}
  vitals: count=70 in the 8 event files
    session-20261213-025903.jsonl:1615 [C>S] 2026-12-13T03:00:09.346 {"type": "vitals", "dead": false, "night": false, "placed": 0}
    session-20261213-025903.jsonl:4351 [C>S] 2026-12-13T03:01:31.307 {"type": "vitals", "dead": false, "night": false, "placed": 0}
    session-20261213-025903.jsonl:7293 [C>S] 2026-12-13T03:02:54.959 {"type": "vitals", "dead": false, "night": false, "placed": 0}
    session-20261213-025903.jsonl:9769 [C>S] 2026-12-13T03:04:17.007 {"type": "vitals", "dead": false, "night": false, "placed": 0}
    session-20261213-025903.jsonl:21311 [C>S] 2026-12-13T03:13:06.357 {"type": "vitals", "dead": false, "night": false, "placed": 0}
    session-20261213-025903.jsonl:36644 [C>S] 2026-12-13T03:17:45.090 {"type": "vitals", "dead": false, "night": false, "placed": 0}
    session-20261213-025903.jsonl:38703 [C>S] 2026-12-13T03:18:22.282 {"type": "vitals", "dead": false, "night": false, "placed": 0}
    session-20261213-102929.jsonl:775 [C>S] 2026-12-13T10:30:47.080 {"type": "vitals", "dead": false, "night": true, "placed": 0}
  hit_refused: count=0 in the 8 event files
  combatants: count=57 in the 8 event files
    session-20261218-101526.jsonl:305 [S>C] 2026-12-18T10:16:09.326 {"type": "combatants", "realm": {"kind": "home", "owner": "b8188d31e57ef9691914e9c8cee7b63c"}, "targets": ["b8188d31e57ef9691914e9c8cee7b63c"], "creative": []}
    session-20261218-101526.jsonl:320 [S>C] 2026-12-18T10:16:10.363 {"type": "combatants", "realm": {"kind": "home", "owner": "b8188d31e57ef9691914e9c8cee7b63c"}, "targets": ["b8188d31e57ef9691914e9c8cee7b63c"], "creative": []}
    session-20261218-101526.jsonl:327 [S>C] 2026-12-18T10:16:12.962 {"type": "combatants", "realm": {"kind": "home", "owner": "b8188d31e57ef9691914e9c8cee7b63c"}, "targets": ["b8188d31e57ef9691914e9c8cee7b63c"], "creative": []}
    session-20261218-101526.jsonl:333 [S>C] 2026-12-18T10:16:17.409 {"type": "combatants", "realm": {"kind": "home", "owner": "b8188d31e57ef9691914e9c8cee7b63c"}, "targets": ["b8188d31e57ef9691914e9c8cee7b63c"], "creative": []}
    session-20261218-101526.jsonl:335 [S>C] 2026-12-18T10:16:17.643 {"type": "combatants", "realm": {"kind": "home", "owner": "b8188d31e57ef9691914e9c8cee7b63c"}, "targets": ["b8188d31e57ef9691914e9c8cee7b63c"], "creative": []}
    session-20261218-101526.jsonl:338 [S>C] 2026-12-18T10:16:18.313 {"type": "combatants", "realm": {"kind": "home", "owner": "b8188d31e57ef9691914e9c8cee7b63c"}, "targets": ["b8188d31e57ef9691914e9c8cee7b63c"], "creative": []}
    session-20261218-101526.jsonl:344 [S>C] 2026-12-18T10:16:20.251 {"type": "combatants", "realm": {"kind": "home", "owner": "b8188d31e57ef9691914e9c8cee7b63c"}, "targets": ["b8188d31e57ef9691914e9c8cee7b63c"], "creative": []}
    session-20261218-101526.jsonl:351 [S>C] 2026-12-18T10:16:23.452 {"type": "combatants", "realm": {"kind": "home", "owner": "b8188d31e57ef9691914e9c8cee7b63c"}, "targets": ["b8188d31e57ef9691914e9c8cee7b63c"], "creative": []}

### grep of PROTOCOL.md for sound/hurt/animation words
  834: `player_hit` is relayed immediately as `player_hurt` to the target with
  842: profile (dev has it) the server relays a `player_hit` only while the
  849: every realm, the hit is dropped without an answer (`player_hit dropped (PvP
  1519: gone mob_hit hit mob_notes notes player_hit target shots mob_frame frame folk_buy
  1547: moderated game_mode mob_roles player_hurt player_slain dungeon_prize ground_items
  1570: edit_realm_prop get_protection player_hit client_info get_hung_pictures watch_realms
  1635: mob_snapshot mob_hit mob_notes player_hurt combatants hit_refused player_slain shots
  1649: `prepare_teleport`, `teleport_landing`, `dimension_outline`, `combatants`,
  1650: `hit_refused`, `ground_preview`, `carts_coupled`, `mirror_glow`,

## Direct answers

### Q1
All 12 C>S `player_hit` frames with the next 12 S>C frames are listed above under "QUESTION 1". Every listing is `line offset  +ms  type  key-fields  [markers]` (key-fields cut to 200). Markers: `V-id` = victim id string present (83/83 `poses_moving`, plus 1 `outfits`, 2 `mob_frame`, 1 `portal_opened`, 1 `portal_closed`, 1 `player_hurt`); `A-id` = attacker id present (83/83 `poses_moving`); `damage=`/`hit.damage=` = damage field (4 `block_damage` with float 0..1, 1 unrelated `player_hurt` with damage 6). No frame in any 12-frame listing contains the hit's own damage value in a hit report, and none has `target` or `by` = attacker.

### Q2
YES — the capturing client is the attacker in all 12 hits (C>S; own id != target in 12/12; e.g. hit 1: own `b1fa4218...` target `699f02a3...`). NO — it received no frame back reporting that hit: no `player_hurt`, no hit/hurt-like frame, no sound/event frame. Across all captures, 158 S>C `player_hurt` were received and 0 of them have `by` == the capturing client's own id. The only hit/hurt-like S>C frame in any 100-line window after any hit is `session-20261216-100132.jsonl:154048` (`player_hurt`, `by` = `26c0c261...`, damage 6), which is the opponent counter-hitting the captured client; the client's own hit 9 lines earlier at `:154039` was damage 1. Examples of what the attacker actually received after its hits (full decoded JSON): `poses_moving` at `session-20261213-025903.jsonl:25438`, `block_damage` at `session-20261216-100132.jsonl:154041`, `outfits` at `session-20261213-104500.jsonl:7473`, and the unrelated `player_hurt` at `session-20261216-100132.jsonl:154048`. No frame type in the server catalog (PROTOCOL.md lines 1531-1552 / 1632-1641) is a sound or hit-event frame.

### Q3
YES — the captured client received `player_hurt` 158 times across 7 capture files (e.g. `session-20261213-102929.jsonl:19312`). Full frame: `{"type": "player_hurt", "realm": {"kind": "home", "owner": "8d21e72af592660c9c673d7c9309b057"}, "by": "8d21e72af592660c9c673d7c9309b057", "hit": {"damage": 1, "from": [176.28883, 66.0, 3.4724257]}}`. The 6 frames after it are listed above: `mob_frame`, C>S `pose_motion`, `poses_moving`, `poses_moving`, C>S `pose_motion`, `shared_book`. Does the victim's client then send `pose_motion` with a changed velocity/`motion`, `vitals`, or `died`? It sends its normal `pose_motion` stream only — the `motion` value simply continues advancing frame to frame before and after the hurt (`11913991339247534080` -> `11932568687710437376` -> [hurt] -> `11970004859612954624` -> `11988586674841845760` -> `12026022846744363008` -> `12044881670183976960` -> `12082313444039983104`). No `vitals` and no `died` frame follows any of the 158 `player_hurt` frames within 100 lines: the 8 C>S `vitals` occurrences in those windows are one burst at the identical timestamp `2026-12-16T10:57:31.897` (login/state sync, `{"type": "vitals", "dead": false, "night": false, "placed": 1}`), and `died` count in all 8 event files is 1 (`session-20261213-025903.jsonl:4470`, `{"type": "died", "cause": "fall"}`, unrelated to combat).

The cross-session pairing above proves the relay direction: Kaugumm's C>S `player_hit` at `session-20261213-104500.jsonl:7436` (target Blubbll, damage 1, from `[176.28883, 66.0, 3.4724257]`) appears 213 ms later as the S>C `player_hurt` at `session-20261213-102929.jsonl:19312` in Blubbll's own capture, with an identical `hit` payload; Kaugumm's capture never receives that `player_hurt`.

### Q4
S>C frame types among the 12 S>C frames after each of the 12 hits (144 frames total): `poses_moving` 83, `mob_frame` 28, `outfits` 8, `block_damage` 4, `clock` 3, `painting_shared` 3, `shared_book` 3, `pong` 2, `portal_closed` 2, `portal_opened` 2, `styled_chat` 2, `player_hurt` 1 (the unrelated counter-hit at `session-20261216-100132.jsonl:154048`), `portal_lead` 1, `progress_rejected` 1, `progress_saved` 1. All are ordinary realm traffic except the one unrelated `player_hurt`; none is a hit/sound/event frame tied to the player's hit. Note: `combatants` is an S>C frame that lists player ids (e.g. `{"type": "combatants", "realm": {"kind": "home", "owner": "b8188d31e57ef9691914e9c8cee7b63c"}, "targets": ["b8188d31e57ef9691914e9c8cee7b63c"], "creative": []}`) and appears 57 times in `session-20261218-101526.jsonl`, but it is not within 12 frames of any `player_hit` (0 of 144) and is a periodic combat-state frame, not a hit report.

### Q5 (PROTOCOL.md quotes)
- `docs/protocol/PROTOCOL.md:834-836`: "`player_hit` is relayed immediately as `player_hurt` to the target with `realm`, `by`, and the validated `hit` payload (`damage`, `from`, optional `ranged` and `effect`), with no fixed per-attacker cooldown."
- `docs/protocol/PROTOCOL.md:837-839`: "The last attacker is credited with `player_slain` when the target reports `died` (both `victim` and `by` are player-info objects `{id,name,realm}`, not raw ids), and hits on a dead or cross-realm target are ignored until `respawned`."
- `docs/protocol/PROTOCOL.md:1547` and `1635` list the server frame names; the only hit/hurt/death frames are `player_hurt`, `player_slain`, `combatants`, `hit_refused`, `mob_hit`, `mob_notes`, `death_notice` — there is no sound or animation frame; `grep -i sound` on PROTOCOL.md finds nothing.
- `docs/protocol/PROTOCOL.md:1721-1725`: "`milestone`, `milestone_detail` and `vitals` are one-way notifications: all captured examples are C>S only (...) with no server reply of those names anywhere in the 105 official session captures." (So `vitals` is not a server->client hurt frame.)

## Conclusion: what our server should send after a `player_hit`

1. **To the ATTACKER: send nothing.** The official captures show 0/12 attackers receiving any frame about their own hit (no `player_hurt` echo, no hit/hurt/sound/event frame; 0/158 received `player_hurt` have `by` == own id). The attacker's own swing/hit feedback is therefore client-local, not a server frame.
2. **To BYSTANDERS: send nothing hit-specific either.** No bystander capture exists (all 99 captures are first-person captures of a participant), so the captures cannot directly show a bystander; but the official server frame catalog has no broadcast hit/hurt/sound frame, and `PROTOCOL.md:834` says `player_hurt` is relayed "to the target". Our server already relays `player_hit` only to the victim as `player_hurt` — this matches the captures exactly.
3. **To the VICTIM (target): `player_hurt`** with `realm`, `by` (attacker id), and `hit` (`damage`, `from`, optional `ranged`/`effect`) — the only frame the official server sends for a hit. Keep it addressed to the target only.
4. **Sparring dummy:** since only the target receives `player_hurt`, and no broadcast frame makes bystanders react, a dummy that should show the hurt reaction and play the hurt sound must be the receiver of `player_hurt` (i.e. treated as the victim/target), not a bystander. The captures contain no dummy; this is the direct implication of the observed relay.
5. **Unverified:** the exact client-side presentation (which animation/sound `player_hurt` triggers in the `Pebble.exe` client) is not derivable from captures alone, and no `hit_refused`/`player_slain` frame was captured in any event file (0 occurrences), so this report cannot describe death/hit-refused follow-ups.
