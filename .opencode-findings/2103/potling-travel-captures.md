# Potling (mob kind 15) realm travel - official session captures

## Executive summary

All 106 `session-*.log` captures under `_re/captures` (~11.5 GB, 20261212 and 20261213-20261220) were streamed line by line, and every packed `mob_frame` `mobs` blob was decoded with the documented 2103 wire order (677,965 records, 0 decode errors). Potlings are identifiable in the packed records by the `b0` byte: every record within 0.5 block of a `potling_*` noise has `b0 == 15`, and `b0` takes 13+ distinct enum-like values in a single file. The result is a clean negative for id-based realm crossing: 116,180 kind-15 records, 107 distinct potling ids, 69 ids in home realms and 38 in dimension realms, and **zero** ids observed in more than one realm. Plaintext `living_mobs` never lists a kind-15 mob at all (only kinds 0-8), so it cannot be used for potling tracking. Hall mob frames are entirely absent from the captures. The only ids that do appear in multiple realms are all in the `>= 2^32` namespace (4294967297+), and six of them are concurrently present in two realms, which proves id reuse rather than movement - so "same id in two realms" is not by itself portal-crossing evidence. Whether a potling gets a *new* id in the destination realm after crossing remains unproven.

## Files scanned

- Every `session-*.log` in `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures`: **106 files, ~11.5 GB** - 5 files from 20261212, 22 from 20261213, 24 from 20261214, 32 from 20261215, 19 from 20261216, 3 from 20261218, 1 from 20261220.
- There are **no session captures for 20261217, 20261219 or 20261221+**; the `server-*.log` files that exist for those dates are logs of our own local test server, not official-server captures (probed for the kind inventory only, see below).
- The `session-*.jsonl` twins were **not** rescanned: they are the same stream in a JSON-lines envelope with the payload base64-encoded, e.g. `session-20261214-225833.jsonl:1`:
  `{"t": "2026-12-14T22:58:36.117", "dir": "C>S", "n": 29, "b64": "eyJ0eXBlIjoiY2hhdCIsInRleHQiOiIuZyA4In0="}`.
  A spot check decoding the first 3000 lines of `session-20261218-105453.jsonl` reproduced the same message vocabulary as the `.log` twin (`pose_motion`, `poses_moving`, `ping`, `pong`, `dimension_outline`, ...).
- No `Pebble.exe` or mod was loaded; this was purely static log analysis.

## Method

- One streaming pass per file: lines were read one at a time and only lines containing a keyword were JSON-decoded; nothing was ever fully loaded into memory.
- `mob_frame` is `S>C` and always carries a `realm`; the client's `C>S` frames never do (14,005 vs 9,871 in `session-20261216-100132.log`), so all realm attribution below uses server-sent frames only.
- `mobs` blobs were decoded per the documented wire order (`docs/builds/2103/mob-frame-schemas.md` section 3.2: LEB128 id, b0/b1/b2, zigzag xyz, u16 yaw, LEB128 f, zigzag g/h/i, u8 list length, zigzag list). The decoder self-tests against the documented captured sample (`id 2374467484`, `b0..b2 = 3,0,255`, `xyz = 10144,4224,17504`, `yaw = 11682`, vector `[100,100,0,0,0,-100,0,0,0,0,0,100,0,0,0,100]`).
- Kind 15 = potling is established in `docs/builds/2103/mob-ai-potling.md:7` ("The potling is mob kind **15** (`0x0F`)").

## Findings

### 1. `living_mobs` never carries a kind-15 mob

Across all 106 captures, `living_mobs` entries had kinds 0-8 only (321,305 entries): kind 0: 190,519, kind 1: 36,151, kind 2: 28,361, kind 6: 57,490, kind 5: 4,239, kind 7: 1,967, kind 4: 1,335, kind 8: 872, kind 3: 371. The scan state records `"kind15": {}` - not one kind-15 entry. Example entry shape (`session-20261213-004531.log:5260`):
`00:50:14.291 C>S 294: {"type":"living_mobs","realm":{"kind":"home","owner":"b1fa4218b9051db29b355a396563d9bd"},"lives":[{"id":4,"kind":2,"kit":0,"p":[236.5,67.0,281.5],"dungeon":false},{"id":5,"kind":2,"kit":0,"p":[236.5,67.0,283.5],"dungeon":false},{"id":6,"kind":2,"kit":0,"p":[231.5,67.0,282.5],"dungeon":false}]}`
The same holds for our local test-server logs (`server-*.log`, kinds 0-8 only), even though those Hall sessions are full of `potling_*` noises - so `living_mobs` is a subset list that excludes potlings, not a full mob census.

### 2. In the packed `mobs` blob, `b0 == 15` identifies the potling

- `b0` behaves like the mob kind byte: in `session-20261216-100132.log` it takes 13 distinct values (`32: 13800, 15: 9602, 11: 4563, 9: 3877, 21: 3841, 8: 3440, 33: 3025, 18: 2570, 7: 1405, 24: 1403, 2: 668, 19: 343, 0: 204`).
- Position cross-check against potling noises: of the 48,741 server-sent records in that file, the records within 0.5 block of a `potling_*` noise position were `b0=15`: 8,810 records (8 distinct ids), `b0=8`: 47, `b0=21`: 42. In `session-20261213-004531.log`, 349 records matched and **all** were `b0=15` (3 distinct ids).
- Worked example, same realm (`home:owner=16b22026`), same file `session-20261213-004531.log`:
  - `:9866` (server mobs blob; decoded records include id 2239409574 at `[74864,3776,60232]`, `b=(15,1,255)` and id 980740962 at `[74592,5248,60896]`, `b=(15,14,255)`):
    `00:52:39.098 S>C 1928: {"type":"mob_frame","realm":{"kind":"home","owner":"16b22026a8bbf965a84bb37d60b45748"},"frame":{"t":361216,"full":true,"mobs":"3+yMyAsGAf+aiQnMP6SLCPL4gIARAAAAEMIByAEAAAAAAAAAAADIAQCOAY0BAKS3g40BGQH/5L0J/k6oxgd8aYCAEANOaBDIAcgBAAAAxwEAAAAAAMgBAAAAyAHti7aTDA0A/9iBCYBNurcHEoKAgBAAAAgQyAHIAQAACscBAAAAAADIAQAAAMgB4tbT0wMPDv/AjQmAUsC3BzQ4gIAQAAAAEMgByAEAAMgBAAAjAAAAyAEAAADIAZiS88kODQD/grwJgEicxgcaN4CAEAAAABDIAcgBAAAKxwEAAAAAAMgBAAAAyAHGxt+oAg4A/8DECYBHwMYH3GWAgBAAAAAQyAHIAQAACMcBAPgEAAAAyAEAAADIAabb6qsIDwH/4JEJgDuQrQdDy4CAEAAAABDIAcgBAAAAAAD/BAAAAMgBAAAAyAGe0avwDwAO/8CyCYBEwK…`
  - `:11059` (potling noise at a matching position):
    `00:53:14.150 S>C 256: {"type":"mob_frame","realm":{"kind":"home","owner":"16b22026a8bbf965a84bb37d60b45748"},"frame":{"t":395716,"town":true,"noises":[{"n":"potling_idle","p":[74859,3802,60225],"v":30,"f":100}`
  - `:11021` (another potling noise in the same realm):
    `00:53:13.458 S>C 260: {"type":"mob_frame","realm":{"kind":"home","owner":"16b22026a8bbf965a84bb37d60b45748"},"frame":{"t":395016,"town":true,"noises":[{"n":"shell_clack","p":[74714,5376,59814],"v":27,"f":87},{"n":"potling_unfold","p":[74656,5184,61280],"v":30,`

### 3. No potling id was ever observed in a second realm

Across all 106 captures: 116,180 records with `b0 == 15` (state: `"b15": 116180`), 107 distinct potling ids, and **0** ids present in more than one realm (artifact `potling_b15_out.json:2`: `"multi": {},`).

- Realm kinds: 69 ids in home realms, 38 in dimension realms, **0 in Hall** (no Hall `mob_frame`/`living_mobs` exist in the captures at all).
- Id range: 45,757,535 .. 4,257,631,118 - all below 2^32, random-looking (no `0x70000000` scheme, no `2^32+n` structure).
- Ids are stable *within* a realm: up to 21,430 records for one id (59 minutes in `session-20261213-161341.log`, home:owner=20130ead), and 3 ids span more than one capture file of the same realm.
- Examples from `potling_b15_out.json`:
  - `:4` `"980740962": "home:owner=16b22026",`
  - `:39` `"1161660168": "home:owner=20130ead",`
- Potling noises were observed in both home and dimension realms, e.g. dimension `book-b3e62f5940a849ff` (`session-20261218-101526.log:60285`):
  `10:43:29.327 S>C 323: {"type":"mob_frame","realm":{"kind":"dimension","key":"book-b3e62f5940a849ff"},"frame":{"t":893566,"mobs":"jYCAgBAiAD++/wLcKNqFA9dDgAJsMTMQCEEAAAAAAAAAAAAAyAGyBQCX5b79Aw","town":true,"noises":[{"n":"potling_idle","p":[23837,2880,22543],"v":30,"f":100},{"n":"cuddly_chew","p":[22752,2432,23072],"v":80,"f":100}]},"notes":[]}`

### 4. Other mob ids do repeat across realms - and that is id reuse, not travel

Tracking every server-sent `mobs` record: 101 ids appeared in >1 realm, **all of them >= 2^32** (`4294967296`, i.e. the `0x1000000xx` namespace): 95 classified sequential by first/last ordering, 6 interleaved. Interleaved means the id was present in two realms at the same time, which rules out a single entity that moved. Example (`potling_match_out.json:4835`): `"id": 4294967440,` in `home:owner=7177a95d` (03:27-20:51) and in `home:owner=df464387` (19:38-19:39) - concurrent. Therefore an id seen in realm A and later in realm B is **not** proof of a portal crossing in these captures.

### 5. `mob_roles` (who is the authority)

81 distinct realm keys were observed. In home realms the owner is normally the authority (`session-20261213-004531.log:272`):
`00:47:07.550 S>C 179: {"type":"mob_roles","realm":{"kind":"home","owner":"b1fa4218b9051db29b355a396563d9bd"},"authority":"b1fa4218b9051db29b355a396563d9bd","peers":["b1fa4218b9051db29b355a396563d9bd"]}`
In dimensions the authority rotates between peers over time - same dimension, 38 s apart (`session-20261216-100132.log:27119` then `:28904`):
`10:13:47.897 S>C 206: {"type":"mob_roles","realm":{"kind":"dimension","key":"book-b3e62f6926d3864f"},"authority":"872a1d189c76fcbbc6c41f22ec54c8c5","peers":["872a1d189c76fcbbc6c41f22ec54c8c5","b8188d31e57ef9691914e9c8cee7b63c"]}`
`10:14:25.939 S>C 171: {"type":"mob_roles","realm":{"kind":"dimension","key":"book-b3e62f6926d3864f"},"authority":"b8188d31e57ef9691914e9c8cee7b63c","peers":["b8188d31e57ef9691914e9c8cee7b63c"]}`
This matters for mob movement: the mobs blob is produced by whoever is authority, so a realm's mob list changes hands with the authority.

### 6. Portals in the captures

13,546 portal messages: `portal_opened` 9,308, `portal_closed` 9,054, `portal_lead` 3,503, `portal_stroke` 681. `portal_lead` destinations are mostly the Hall (788 leads) with a long tail of home and dimension destinations; portal shapes are `drawn` 8,252 / `stand` 1,059. Examples (`session-20261213-004531.log:5227` and `:5228`):
`00:50:13.846 C>S 153: {"type":"portal_opened","portal":{"id":9223372036854775808,"tint":[150,150,162],"shape":{"kind":"stand","stands":[[353,75,137]],"axis":1}},"fresh":false}`
`00:50:13.847 C>S 120: {"type":"portal_lead","id":9223372036854775808,"lead":{"realm":{"kind":"hall"},"open_both":true,"exit_open_both":false}}`

## What remains unproven

- **Whether potlings cross realms at all.** No positive instance exists in these captures. A crossing with a *reassigned* id would be invisible to this analysis, so "potling ids are realm-scoped" is observed, "potlings never cross portals" is not proven.
- **Whether mob ids are reassigned on realm entry.** The `>= 2^32` ids are reused across realms (proven by the interleaved cases), while potling ids are all `< 2^32` and never repeat across realms; the id lifecycle itself is not established.
- **Hall / Hub potling behaviour**: no Hall `mob_frame` or `living_mobs` exists in these captures, so Hub potlings (the `0x70000000` scheme) cannot be studied from them.
- **`sent` reconciliation**: no `mob_frame` in the 106 captures contains a `sent` array (`"sent":` has zero matches), so the sent-list changes around a transition could not be examined.
- **`b0` == kind across builds**: validated on the 2103 schema and these captures; per-build differences were not checked.
- Correlation of potling disappearance/appearance with a portal event was not attempted: without stable ids across realms there is no way to link the two sides.

## Artifacts

Written by this scan, next to the captures: `potling_scan_state.json` (keyword scan, kind inventory), `potling_b15_state.json` / `potling_b15_out.json` (kind-15 ids per realm), `potling_match_out.json` (all-id realm table), `potling_second_pass.json` (potling noises per realm, portal lead targets), and the scripts `potling_scan.py`, `potling_b15.py`, `potling_match.py`, `potling_second_pass.py`, `id_realms.py`, `id_realms2.py`, `b0_probe.py`, `target_probe.py`.
