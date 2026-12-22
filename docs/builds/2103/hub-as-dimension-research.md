# Hub as a dimension: making Home portals preview OUR Hub map

Research note for a design change: show OUR imported Hub map (not the real
`/hall` terrain) in the portal preview, and make portals created in a Home
world target our Hub instead of the standard Hall destination.

- Target build: `2026122103` ("2103"), `Pebble.exe` 54,910,976 bytes,
  SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`,
  image base `0x140000000` (`docs/builds/2103/README.md`).
- Static evidence only: no game was launched for this note. Wire evidence
  comes from the read-only captures in `_re/captures/` and the dev-server
  frame logs in `znw_pb-server/runtime/logs/`.
- Method for the frame counts below: every line containing a JSON frame in
  all `_re/captures/session-*.log` and `znw_pb-server/runtime/logs/server-*.log`
  was parsed, the current realm tracked from `joined`, and `peek_realm` /
  `portal_lead` targets tallied per current realm.

## Verdict summary

| part | verdict |
|---|---|
| Hub as a normal DIMENSION realm (join, snapshot, signs, chests, doors) | **feasible** - the server already runs arbitrary dimensions; `/hub` must join a dimension key and the directory must hide it |
| New Home portal defaults to our Hub | **not feasible server-side alone** - the client authors and keeps the destination locally (`dest:null` -> `{"kind":"hall"}`); a client patch (or a progress rewrite experiment) is needed |
| Portal preview shows our map once the lead names our dimension | **partially feasible** - the client does peek dimension destinations, but it generates base terrain from `seed`/`terrain` and pages edits 64 at a time; a dense 675k-cell map is minutes of paging |
| `/hall` keeps the real Hall | **feasible** - it is a separate storage key (`hall:real-hall`) |
| Existing portals that already name `hall` | **unchanged** - they still enter our Hub; their preview stays the client-built Hall |
| Rotating Hub doors (`hub_portals.json`) | **expected to keep working** - they are progress bindings (`portal_origins`) to dimension keys, independent of the Hub's realm kind |
| `/hub` Hall-spawn snap mod | **must be reworked** if `/hub` stops joining the Hall |
| `/edit` editable clone shared with `/hub` (`editable:false`) | **feasible** as one dimension key with a per-session read-only flag; needs server code |

## a. Portal destination model and the default for a new Home portal

### The realm reference

A realm reference is an internally tagged enum with tag `kind`
(`docs/src/world/WORLD.md:204-217`):

- `{"kind":"hall"}` - unit variant,
- `{"kind":"home","owner":"<player id>"}`,
- `{"kind":"dimension","key":"book-..."}`.

The 2103 serde metadata agrees: `struct variant Realm::Home with 1 element`
(0x142eef650 region), `struct variant Realm::Dimension with 1 element`
(0x142ef0bc0 region), `struct variant Realm::Dimension` (0x142e3e8bd), and no
`Realm::Hall` metadata string at all - Hall is a field-less variant. A raw
scan of the image for `Realm::Hall` returns nothing (`_re/find_str.py`).

### Where a portal's destination lives

A placed portal is a **realm object**, not a block state. The client announces
it with two client->server frames and the server owns the record
(`docs/protocol/PROTOCOL.md:255-300`):

```json
{"type":"portal_opened","portal":{"id":9223372036854775808,"tint":[150,150,162],"shape":{"kind":"stand","stands":[[181,98,80]],"axis":0}},"fresh":false}
{"type":"portal_lead","id":9223372036854775808,"lead":{"realm":{"kind":"hall"},"open_both":true,"exit_open_both":false}}
```

The destination is the `lead.realm` field. The client also keeps its own copy
in the progress save: `stand_portals` is
`[[realm, [{id, stands, axis, color, dest, hue, name, book, came, ...}]]]`
(`docs/protocol/FORMATS.md:100-101`), and `portal_origins` binds Hall door
frames to dimension keys (`docs/protocol/PROTOCOL.md:843-846`).

Decoding `_re/progress_pages.json` with `_re/decode_progress.py` shows a Home
stand portal whose destination field is **null**:

```
entry realm: {"kind": "home", "owner": "b1fa4218b9051db29b355a396563d9bd"}
{"id": 0, "stands": [[353, 75, 137]], "axis": 1, "dest": null, "hue": null, ...}
```

That same portal is announced on the wire as `{"kind":"hall"}` (below). So
`dest:null` behaves as "the Hall", i.e. the Hall is the fallback destination,
not a stored dimension id. This is an inference from one save sample plus the
wire frame; the exact `dest -> lead.realm` mapping is not proven statically.

### The default is the Hall - wire proof

Across all captures and dev logs, **1079 of 1103** `portal_lead` frames sent
while the session was in a Home realm named `{"kind":"hall"}` (16 named a
dimension, 5 had no realm, 3 named a Home). Examples:

- `_re/captures/session-20261213-004531.log:5227-5228` (in Home):
  `portal_opened` stand `[[353,75,137]]` immediately followed by
  `portal_lead ... lead.realm {"kind":"hall"}`.
- `_re/captures/session-20261213-033138.log:16425` then `03:39:47.219-221`
  (joined Home): two stand portals are re-announced, both with
  `lead.realm {"kind":"hall"}`.
- `_re/captures/session-20261213-004531.log:9854` - the server replay of a
  Home->Hall stand portal adds the Hall exit shape:
  `"exit":{"kind":"stand","stands":[[64,65,64]],"axis":1}` (the real Hall's
  Home portal stand, `docs/protocol/PROTOCOL.md:883-886`).

So "the standard portal dimension id used by the home world" is the Hall realm
ref `{"kind":"hall"}` - a realm kind, not a dimension key.

### The code path

The only statically labelled `src/portalgame/hall_home.rs` function that
constructs a Hall realm ref is `0x1404609c0` (`hall_home.rs:306`). Tarnish
decompiles the construction as:

```c
*puVar8 = 0x6c6c6168;          // "hall"
uStack_a0 = 4; uStack_90 = 4;  // ptr/len
...
uStack_48 = sub_1419cc3b0(param_1 + 0xd7c0,uVar1,&uStack_b0,uStack_5b,puVar14);
...
*(undef8 *)(param_1 + 0x19d3c) = uStack_58;   // player position
```

It is called from realm-side functions at `0x1403a7480` / `0x1403a7edd`,
`0x1403b4ad1` and `0x1403c4568` (`_re/xrefs_rip`). This is the Hall<->Home
entry path; it proves the Hall realm ref is built in `hall_home`, but the exact
instruction that stamps a *newly placed* portal's lead was not separated in the
static map (the source map only labels panic sites). **Unknown:** the precise
store of the default; a runtime hook on the `portal_lead` serializer is the
shortest way to find it.

### Update (2026-12-22): the drawn default is the unbound lead, and Hall is skipped

A live 2103 run with the `hub_portal` native hooks enabled (`--native-mods all`)
still announced a freshly DRAWN Home portal as `{"realm":{"kind":"hall"},
"open_both":false,"exit_open_both":true}` (no exit), so the hooks at
`0x1402FC922` / `0x1402FA102` do not reach that default. Both sites are in
`sub_1402f3e60` (0x1402F3E60-0x1402FD89A), which resolves realms and updates
portal records (`client+0xd8c0`, stride 0x128, id at `+0xf0`) but only READS
the destination caches (`client+0x6a48`, `client+0xe780`). The client also
special-cases a `hall` destination in `sub_1404825e0` (portal use/preview): it
builds no preview image (so the aperture shows the client's built-in Hall, and
only `watch_realms` - poses - is sent) and sends no `join` on entry. A drawn
Home portal therefore needs its default lead rewritten to the `zhub` dimension
(with the Hall exit stand), not just the record's Hall key; a resolver-wide
rewrite would also turn the Home's normal Hall exit into a dimension join and
bring back the generated base around our deck.

## b. Who creates the portal, and whether the server can substitute the destination

### Frames

There is no separate "create home portal" client request. A placed portal is
`portal_opened` (geometry, tint, `fresh`) followed by `portal_lead`
(destination). `home_portal_opened` / `home_portal_rejected` are **server->client**
frames: `home_portal_opened` is observed as the reply to a Home `peek_realm`
(`znw_pb-server/runtime/logs/server-20261219-145803-116.log:915-916`):

```
14:58:59.805 C>S 127: {"type":"peek_realm","request":1,"realm":{"kind":"home","owner":"a4baae40..."},"after":null,"cached":null}
14:58:59.992 S>C 137: {"type":"home_portal_opened","request":1,"owner":"a4baae40...","name":"test","seed":9463094174888386366,"terrain":8}
```

`home_portal_rejected` (ServerMessage pool at 0x142e2d3fe) never appears in any
capture or dev log, so its exact trigger is unobserved - it is the failure
counterpart of that peek reply, not a portal-creation request.

### What the server does with a lead

`znw_pb-server` stores the lead and relays it to everyone **except the sender**
(`src/ZnwPbServer.Core/Server/GameServer.World.cs:2152-2173`):

```csharp
entry.Lead = lead;
SavePortalLedger(key, ledger);
BroadcastRealm(realm, Json.Obj(
    ("type", "portal_lead"), ("player", state.Id),
    ("id", pid.Value), ("lead", lead)), excludeId: state.Id);
```

The Python parity server does the same. The official server behaves alike:
it replays other players' portals on join and never the joining client's own
(`docs/protocol/PROTOCOL.md:271-281`).

### Consequence

The owner's preview is built from the owner's **local** lead, which the server
never echoes back. A server-side rewrite of the stored lead therefore changes
what *other* players see, not the owner's aperture. To make the owner's Home
portal show our Hub:

1. **Client patch (robust):** change the default lead for portals placed in
   Home from `Realm::Hall` to `Realm::Dimension("<hub key>")`. Site unknown;
   find it by hooking the `portal_lead` serializer arm (2103 serializer
   `0x141211DD0`, tag table `0x142E25030`; see
   `docs/builds/2103/protocol-formats-saves.md:19`) and walking one caller up.
2. **Progress rewrite (server-only experiment):** the server already rewrites
   progress pages at login for the Hub door rotation
   (`docs/protocol/PROTOCOL.md:856-864`). It could also rewrite Home
   `stand_portals[].dest` from `null` to our dimension key before sending
   `progress`. Whether the client derives `portal_lead` from `dest` is
   unproven (the one decoded sample has `dest:null` and lead Hall), and the
   client may re-upload its own copy; this must be tested in-game.
3. **Echo experiment:** send the owner a `portal_lead` for its own portal id
   with the Hub dimension. This contradicts the current no-echo rule (an echo
   of `portal_opened` makes the client close portals, `PROTOCOL.md:278-281`);
   a lead-only echo may be harmless, but it is a risk.

## c. Preview path for dimension destinations

### When the client peeks

`peek_realm` is sent while a destination is in view/focus, repeatedly, with
`cached:[seed,revision]` on repeats. Wire counts per current realm:

| current realm | peeked realm | frames |
|---|---|---:|
| hall | home | 11344 |
| hall | dimension | 8963 |
| home | home | 3571 |
| dimension | dimension | 2490 |
| home | dimension | 1171 |
| dimension | home | 558 |
| hall | hall | 2 |
| **home** | **hall** | **0** |

The client never peeks a Hall destination from Home (or from a dimension),
which is the documented no-peek rule (`docs/src/world/WORLD.md:390-400`). A
dimension destination **is** peeked from Home, so making the Hub a dimension
does route it through the native preview path.

### Page shape

`docs/protocol/PROTOCOL.md:783-810` and the 2103 metadata
(`struct RealmPeekPage with 7 elements`, field run `terrain home_size revision
unchanged edits`, 0x142eed700 region):

- `page.seed` and `page.terrain` describe the destination; the client
  generates the base world locally from them and applies `edits` on top.
- `edits` are merged base+edit cells sorted by `(x,y,z)`, at most 64 per page.
- `next` is the last position of the page while more edits follow; the client
  re-requests with `after=next` and the same `request` id.
- `cached:[seed,revision]` short-circuits a repeat peek to one terminal page.

Captured sequence (`_re/captures/session-20261213-033138.log:5068-5086`,
portal lead exit centre `[719.5,59.5,719.5]` at line 4629):

```
03:35:50.725 C>S {"type":"peek_realm","request":1,"realm":{"kind":"dimension","key":"book-b3e62fcee630135a"},"after":null,"cached":null}
03:35:51.031 S>C {"type":"realm_peek",...,"page":{"seed":12963101143104230234,"terrain":8,"revision":9005,"unchanged":false,"edits":[...64...],"next":[43,85,1184]}}
03:35:51.237 C>S {"type":"peek_realm","request":1,...,"after":[43,85,1184],...}
```

That sequence took **70 pages** (all 64 edits each) at roughly 0.2-0.4 s per
page. `terrain` is a terrain/recipe version (values 8 and 33 in the captures),
not a world type; the dimension's `custom` pack is carried by
`DimensionInfo`, but `RealmPeekPage` has no `custom` field, so the preview's
base is the default generator for the seed.

### Arrival point

The page carries no arrival point. The destination portal's `exit` shape in
`portal_lead` is the best candidate for the preview camera: the example above
has exit `[719.5,59.5,719.5]`, and joined positions in that world are around
`[706,65,706]` (`session-20261213-033138.log:32757`). This correlation is
suggestive, not proven.

### Volume estimate for our Hub

Our Hub (`znw_pb-server/worlds/hub/hall_cells.txt`, 675,629 cells, bounds
x 0..127, y 48..127, z 0..127, decoded with the same 7/9-byte cell format as
`HubMap.DecodeCells`) is dense. Around the arrival point
`[70.7053,65,64.4698]` (`_re/state/hall/spawn.json`):

| box | cells | pages at 64/page |
|---|---:|---:|
| +/-16 | 33,233 | 520 |
| +/-24 | 95,510 | 1,493 |
| +/-32 | 173,744 | 2,715 |
| +/-48 | 394,362 | 6,162 |
| whole map | 675,629 | 10,560 |

At the observed 0.2-0.4 s per page, even a +/-16 preview is 2-6 minutes, and
the full map is 35-70 minutes. The current `SendHubPeek` deliberately sends one
64-cell page (`GameServer.World.cs:2700-2731`). Feasible only if one of these
holds: the client accepts pages much larger than 64 (the 64 limit is the
official server's choice, no client-side cap is known), the preview only needs a
surface shell, or a seed is chosen whose generated base already approximates the
Hub. All three are unverified.

## d. Joining a dimension realm

Captured dimension join (`_re/captures/session-20261213-033138.log:32757`):

```
{"type":"joined","realm":{"kind":"dimension","key":"book-b3e62fef78bc679e"},"seed":12963101283001853854,"terrain":8,"revision":3,"editable":true}
```

Compare our Hall join (`...:16266`): `{"kind":"hall"},"seed":null,"revision":1342,"editable":false`.
After `joined` the client sends `get_block_snapshot` for the realm and receives
`block_snapshot_cells` pages (`docs/protocol/PROTOCOL.md:126-131`), plus
`about_dimension` / `dimension_about`, signs/chests/furnaces requests
(`session-20261213-033138.log:32757` onward).

`joined` carries no spawn. The official server places the player with a
`teleported` frame after the dimension join
(`_re/captures/session-20261213-025903.log:8687`):

```
{"type":"teleported","target":{"id":"699f02a3...","name":"AstraFortuna","realm":{"kind":"dimension","key":"book-b3e62ffaedc7b04a"}}}
```

Our server currently sends no teleport on a dimension join
(`GameServer.Social.cs:180-187` only sends `joined`), so a Hub-as-dimension
join would leave the player at the client-computed spawn for the seed (hundreds
of blocks from our 0..127 map, e.g. `[706,65,706]` above) unless the server
sends `teleported` to the Hub arrival point.

`/hub` / `.hub` changes:

- C# and Python `join_realm` already handle dimension realms generically.
- `.hub` currently joins the Hall: `_re/server.py:4726-4728`
  (`join_realm(c, state, {"kind": "hall"})`) and
  `GameServer.Social.cs:2021-2024` (`JoinRealm(state, RealmRef.Hall)`).
- The clientside `/hub` snap mod arms a Hall-spawn snap and swallows `/hub`
  when already in OUR Hub (`mods/clientside/src/slash_prefix_1207.py:39-54`).
  If `/hub` joins a dimension, that snap would drag the player to the Hall
  spawn coordinates inside our dimension - it must be disabled or made
  dimension-aware. With a server `teleported`, the snap is unnecessary.

`/hall` stays as is: `RealmRef.RealHall` has the same wire shape but the key
`real-hall` (`Models.cs:18-27`), and `.hall` joins it (`server.py:4729-4731`).

## e. Directory visibility

`DimensionInfo` has 6 elements; the 2103 field-name run next to
`struct DimensionInfo with 6 elements` starts `key title custom shown`
(0x142eed7ae), and captured entries carry `key`, `title`, `seed`, `terrain`
and optional `custom` (`docs/server/CREATIVE_HOME.md:33-41`). `shown` exists as
a field, but the server already controls the list:

- `SendRealmList` only appends a Creative Home for its owner
  (`GameServer.World.cs:319-330`), and a Creative Home is still joinable by key.
- `docs/server/CREATIVE_HOME.md:42-45`: listed only to the owner and to a
  visitor that explicitly joins it; `lookup_dimensions` exposes it only to the
  owner or a session inside it.

So the Hub dimension can simply be omitted from `realms` /
`dimension_directory` for non-owners and still be joined by
`{"kind":"dimension","key":"..."}`. `.realm random` / `.random` pick from that
cached directory (`docs/mods/MOD_COMMANDS.md:598`,
`docs/server/PROXY.md:44`), so omission also keeps the Hub out of random.
Whether the client additionally honours `shown:false` is unverified; the
server-side omission needs no client change.

## f. The eight rotating doors inside our Hub

The doors are client-side Hall portal frames whose destinations are dimension
keys kept in progress: `portal_origins` binds the eight door frames to
dimension keys, `book.return_doors`/`book.came` hold the return doors, and
`book.list` holds the destination records (`docs/protocol/PROTOCOL.md:843-846`;
`FORMATS.md:100-101`). The local server overlays a fresh rotation onto every
saved progress in `get_progress` (`PROTOCOL.md:856-864`,
`znw_pb-server/worlds/hub/hub_portals.json`, `_re/hub_portals.py`).

Those bindings do not depend on the realm kind of the world the doors stand in:
a dimension can contain portals to other dimensions like any other realm. The
only Hub-as-dimension change that touches them is that the client must load the
same progress at login (it does - progress is realm-independent), so they are
expected to keep working. Risk: if the Hub realm gets a new storage key, any
Hub-specific progress overlay keyed on the old `hall` key must be re-pointed.

## Implementation plan

### Server (znw C# and `_re/server.py` parity)

1. **Register the Hub as a dimension.** Add a Hub dimension key (e.g. `hub`)
   with `DimensionInfo` (title, seed, terrain, optional `custom` void pack) and
   back it with the existing Hub cells. Keep the `hall` realm as an alias so
   existing portals that name `hall` still enter the same map.
2. **Point `/hub` at it.** Replace the Hall join in the `.hub` command with
   `join_realm(..., {"kind":"dimension","key":"hub"})` in both servers.
3. **Place the player.** After `joined` + snapshot, send `teleported` (or
   `prepare_teleport`/`teleport_landing`) to the Hub arrival point
   (`_re/state/hall/spawn.json`). This mirrors the official dimension join
   (`session-20261213-025903.log:8687`).
4. **Hide it from the directory.** Do not add it to `RealmCatalog` /
   `SendRealmList` for ordinary sessions; keep `RealmRef.FromJson` able to
   resolve the key for `join`, `peek_realm`, `get_block_snapshot`, signs,
   chests and props.
5. **Serve the preview.** Generalise `SendHubPeek` to the dimension path:
   answer `peek_realm` for the Hub key with bounded pages around the arrival
   point (configurable page size), `next:null` when the budget is spent, so
   the sequence always terminates.
6. **Do not rewrite leads silently.** If the progress-rewrite experiment is
   tried, gate it behind a profile flag and keep `/hall` untouched.

### Client (minimal)

- **No patch needed** for joining the Hub, hiding it, or the doors.
- **A patch is needed** for a new Home portal to default to the Hub: change the
  default lead (currently `{"kind":"hall"}`) to the Hub dimension key. Locate
  it via the `portal_lead` serializer (`0x141211DD0`, table `0x142E25030`) and
  the `hall_home` Hall-ref construction at `0x1404609c0`.
- **Rework `/hub` snap** in `slash_prefix_1207.py` (or rely on the server
  teleport and drop the snap for the Hub).

## Follow-up design: `/edit` and a shared editable Hub dimension

Two follow-up requests: (1) inject our blocks into the Hall type so `/hub`
lands in the Hall "dimension" with the real terrain, and (2) add `/edit`, an
editable Hub clone whose chunks `/hub` shows, with `/hub` `editable:false`.

### (1) Injecting into the Hall type is already what a join does

`/hub` joins the Hall realm (`GameServer.Social.cs:2021-2024`,
`JoinRealm(state, RealmRef.Hall)`) and the Hall block snapshot is OUR map:

```csharp
// GameServer.World.cs:626
if (realm.Kind == "hall") return _hub.Cells;
```

`/hall` is the same realm kind with the `real-hall` key and the official
overlay. So on join you already land in the Hall realm kind with our imported
map. What cannot be injected that way is the client's hardcoded Hall base and
the preview aperture: a Hall `joined` has `seed:null`, no `terrain`, and the
client draws its own Hall template around the server overlay
(`docs/src/world/WORLD.md:296-307`, `:390-400`). The overlay can add or
override cells but cannot replace the generated base; only a dimension join
gives the client a base it regenerates from `seed`/`terrain` with our edits on
top. That is why the preview problem needs the dimension route, not more
injection into the Hall.

### (2) `/edit` + `/hub` on one dimension key

- One dimension key (e.g. `hub-edit`) backs both commands and one world
  record, so edits made in `/edit` are the chunks `/hub` reads.
- `/edit` joins `{"kind":"dimension","key":"hub-edit"}` with
  `editable:true` and a server `teleported` to the Hub arrival point.
- `/hub` joins the SAME key with `editable:false` (read-only view). The
  `joined` frame's `editable` field is server-sent (`GameServer.Social.cs:184`,
  `_re/server.py:7544`), so a per-session read-only flag is enough; the client
  then shows the realm as non-editable. `editable` is not part of the realm
  identity, so both sessions share the same world and revision.
- A revision bump from an `/edit` edit invalidates `/hub`'s cached peek
  `[seed,revision]` (`docs/protocol/PROTOCOL.md:802-806`), so the `/hub`
  preview re-pages and shows the edit chunks.
- The key is omitted from `realms`/`dimension_directory` (section e), so it is
  joinable but not listed.

Implementation points:

- C#: a `HubEditKey` constant + `RealmRef.Dimension(HubEditKey)`; command arms
  next to `.hub`/`.hall` (`GameServer.Social.cs:2021-2032`); a session
  read-only flag consumed where `editable` is written
  (`GameServer.Social.cs:180-187`) and where block edits are accepted;
  `teleported` after join; route `HubMap` cells to the dimension key; omit it
  from `RealmCatalog`.
- Python parity: the same arms in `_re/server.py:4726-4731`, the same
  `editable` expression in `join_realm` (`_re/server.py:7541-7544`), a
  read-only session flag, `teleported`, and `realm_entry`/`new_realm` serving
  the Hub cells for the key.
- Client: no patch for `/edit` or for `/hub editable:false`. The Home-portal
  default lead still needs the patch from section b before any of this is
  visible in a Home portal preview.

Scope note: this session is the documentation-only research pass (the task
explicitly excludes mod and server code changes), so the server changes above
are specified but not applied here.

## Risks

- **Preview volume/latency** (largest): 675k cells at 64 cells/page is 10,560
  round trips; even +/-16 is 520. Needs a larger page size (unverified) or a
  much smaller preview region.
- **Preview base terrain** is generated from `seed`/`terrain` without the
  dimension `custom`, so the generated hills under our edits may show through.
- **Preview camera/arrival point** is not carried in `realm_peek`; it is
  probably the destination spawn or the `exit` portal. If it is the generated
  spawn (~700,700), our 0..127 map is not even in view.
- **Spawn placement** on join: without a server `teleported` the player lands at
  the generated spawn.
- **`/hub` snap**: the current mod snaps to Hall spawn; it must change.
- **`/hall` unchanged**: keep the `real-hall` key and its read-only behaviour.
- **Rotating doors**: progress overlay must stay realm-independent.
- **Existing players' portals** that already name `hall`: they keep entering
  our Hub, but their preview stays the built-in Hall; no migration reaches the
  client's local save.

## In-game test plan

1. Join with `/hub`: confirm `joined {kind:dimension,key:hub}`, the snapshot
   pages, and that the player lands at the Hub arrival point (`teleported`).
2. `/hall`: confirm the real Hall still loads read-only and is unchanged.
3. Place a portal in Home and read the outgoing `portal_lead`: is it still
   `{"kind":"hall"}`? With the client patch, is it the Hub key?
4. Stand at that portal and watch `peek_realm` / `realm_peek`: confirm the
   client peeks the Hub dimension, count pages until the first drawn frame,
   and screenshot the aperture.
5. Repeat with larger server page sizes to find the client's real cap.
6. Enter the portal: confirm the join and arrival point, then walk back.
7. Use one of the eight Hub doors and confirm it still reaches its dimension.
8. Reconnect and confirm portals persist (server ledger + client save).
9. `/edit`: confirm the editable clone loads, edit a block, then `/hub` and
   confirm the `joined` frame has `editable:false` and the changed chunk is
   present (and the portal preview re-pages after the revision bump).
10. In `/hub`, try to edit a block: confirm the server refuses and corrects it
   (`blocks_rejected` / `blocks_changed` with `by:""`), i.e. read-only is
   enforced server-side, not only by the `editable` flag.

## Open unknowns

- The exact client instruction that stamps a new Home portal's default lead.
- Whether `stand_portals[].dest` feeds `portal_lead` (progress rewrite option).
- Whether the client accepts more than 64 edits per `realm_peek` page.
- Where the preview camera sits for a dimension destination (spawn vs exit).
- Whether the preview draws progressively or only after the sequence ends.
- Whether `DimensionInfo.shown:false` hides an entry client-side.
- Whether a peek-derived base terrain can be suppressed with a chosen seed.
- Whether the client fully honours `editable:false` for a dimension, or still
  sends edits that the server must reject and correct.
