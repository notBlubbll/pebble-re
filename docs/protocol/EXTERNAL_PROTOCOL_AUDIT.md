# External protocol comparison

This compares every section and all eight divergence rows of
[`hayattgd/pebble_client/PROTOCOL.md` at commit `b483a168`](https://github.com/hayattgd/pebble_client/blob/b483a168002740ebe6a6c1d6797fde3bebbc1b5b/PROTOCOL.md)
with our observations. Its live-test claims are the other project's reports,
not tests we ran. Our evidence mixes build 1204 and 1206 captures, a 1207
capture, static or modeled 1207 analysis, and static analysis of the installed
build 2026121602 (`Pebble.exe` SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`, 45,645,824 bytes,
image base `0x140000000`); claims do not automatically carry across builds.
Private captures, credentials and world data are not reproduced here.

**Observed** means a specified sample supports a shape or value, not a
universal rule. **Partial** means some parts have evidence but others do not.
**Unverified** means not independently confirmed here. We did not connect to
the official server to reproduce the external live tests.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

The external comparison above is written against the 1602 baseline. For build
`2026122001` the local protocol evidence is: ServerMessage 158 -> 190 tags,
ClientMessage 139 -> 179 arms, the same `hello`/`welcome`/`joined` shapes and
40 new client variants (see [`PROTOCOL.md`](PROTOCOL.md) and
[`docs/builds/2001/protocol-formats-saves.md`](../builds/2001/protocol-formats-saves.md)).
External live-test claims were still not reproduced here.

## Section-by-section

| External section | Comparison |
|---|---|
| Transport and framing | TCP, scheme-dependent TLS, 4-byte big-endian length, UTF-8 JSON, `0x4000` cap and `type` tag agree with [our notes](PROTOCOL.md#transport). The largest frame is a sample statistic, not a limit. |
| `hello` | The illustrated fields and website ticket shape are observed. Official rejection of missing/mismatched credentials, name limits, one-session policy and the external live tests are unverified by us. The local emulator's guest policy is not official policy. Token rotation has been observed locally but is not guaranteed in every session. |
| `welcome` | The illustrated field names, server-issued reconnect token and subsequent `friends`, `roster`, `poses` agree with captures. `home_terrain` is a per-world version: `8`/`9` in older captures, `33` for every world in the Dec-18/Dec-20 captures. |
| Lobby, join, leave | Many listed message types and `join`/`joined` shapes are observed. Ordering, counts and the exact leaving/save sequence vary by capture. The welcome/joined seed and terrain comparison applies to joining one's own home, not generally to another owner's home. The public external leave log contains `why:"title"`. |
| Snapshot framing | The public external sample contains one complete 112-byte payload, consistent with 16 ordinary `<HHBH` records. Our ordinary samples independently agree: x and z are little-endian u16, y u8, state u16; JSON positions use x/y/z order. They are edit overlays rather than full terrain dumps. |
| Snapshot scope and order | Not a universal seven-byte decoder: extended cells set bit 7 (`0x80`) of the y byte, store y with that bit cleared, and append a two-byte little-endian extension after `state` (observed `0xffde`/`0xffdf`). The captured 5389-byte Hall snapshot decodes as 755 cells (52 extended, sorted x/y/z); a live official Hall snapshot on 2026-12-15 (revision 1351) returned 5410 bytes / 758 cells (52 extended). The public 16-record sample is consistent with both orderings and does not distinguish them. |
| Edits and revision | `edit_blocks` and `blocks_changed` shapes are observed; `by` is an editor identifier in the sample, and state 0 is air. In one 1206 home segment, 24 revision increases of one accompanied two-edit frames. A separate increment for each cell is therefore unsupported. Universal monotonicity, batch rules and exact echo semantics remain unverified. |
| Block IDs | The inspected 1207 lookup splits packed state into `block_id = state >> 6` and `data = state & 63`. The external list's IDs and names largely agree with our **modeled**, not live-verified, reconstruction in [BLOCKS.md](../src/blocks/BLOCKS.md). Splitting data into sub/variant nibbles is arithmetic; their general semantics are not established. |
| Door, creative access and unnamed IDs | Door bottom/top, open-bit behavior, the 31-placement comparison, unavailable creative items and the external screenshot remain external observations, not locally reproduced tests. Our model supplies candidate names for the external's unnamed IDs 39, 51, 52, 61 and 237 and for bedrock ID 9; none is a live placement confirmation. |
| Coordinates | The reported 384-wide, height-128 world is a specific external in-game observation, not an established protocol invariant. The 1207 client has configurable horizontal sizes, and one examined path conditionally adds/subtracts a period rather than applying general modulo. Wire negativity, inbound mapping, universal height limit and per-account size differences remain unverified. See [WORLD.md](../src/world/WORLD.md). |
| Profile synchronization | `progress` and `save_progress` pages encode pieces of one gzip stream. Concatenate decoded pages by index before decompressing. The observed gzip header matches the external example, but header bytes, page counts, profile sizes and key counts are not universal requirements. |
| Movement and presence | 1207 samples support `pose_motion` and parallel `poses_moving` fields; the 1602 vocabulary check still finds both `pose` and `pose_motion`. Rates and the external `outfits`/head-look timings are sample-specific; `motion` meaning is unknown. An official capture contains both matching and +1 `pong` nonce relationships; the exact rule is unknown. The local emulator applies the +1 reply to odd `PB...` nonces outside the echo set and echoes the rest. |
| Notable small messages | Public external logs independently show the described field shapes for `vitals`, client `clock`, `outfit`, `living_mobs.lives` and `portal_opened`, and the value `milestone.stage:"got_control"`. Six sampled `realm_props` entries have `prop` strings that themselves parse as JSON. These are observations of that sample, not complete schemas. |
| Open questions | The exact nonce rule, `motion` meaning, general variant semantics, online bounds, snapshot paging, official ticket issuance rules and voice codec remain open. |

## Eight divergence rows

| Topic | Result |
|---|---|
| `cells` vs six-varint reading | The old six-varint interpretation is incorrect for ordinary samples; fixed seven-byte records are not universal because extended cells add a 2-byte extension after a flagged y byte. |
| `chat_styled` vs `styled_chat` | `styled_chat` is observed; the older name was a flattened metadata misreading. |
| `chat_name_styles` vs `name_styles` | `name_styles` is observed. |
| `friends` / `roster` direction | Both are observed server → client; do not infer direction exclusively from flattened metadata. |
| `living_mobs` field | `lives` is observed on the wire; `live` appeared in a flattened name run. |
| Handshake credential | Guest/local server accepts synthetic credentials; the external report's official-server rejection was not reproduced here. These are different servers. |
| `home_terrain` 8 vs 9 vs 33 | Observed across accounts and time: 8/9 in older captures, 33 for every world in the Dec-18/Dec-20 captures. It is a per-world version, not a build constant. |
| `pong` nonce | Both unchanged and +1 relationships have been observed; exact behavior remains unknown. |

## Build 2026121602 vocabulary check

Static, read-only analysis of the installed build (SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`) confirms the
wire vocabulary the local server implements is still present in the `.rdata`
string/enum tables (around file offset `0x237c400`): `pose`, `pose_motion`,
`motion`, `poses`, `poses_moving`, `ground_items`, `get_ground_items`,
`take_ground_item`, `release_ground_items`, `mob_frame`, `living_mobs`,
`mob_roles`, `clock`, `shots`.

A full rescan of the 1602 client serializer
(`0x140622440..0x140627D89`, 139 variants) and the `ServerMessage` tag table
(`0x14237F8B8`, 158 entries) found 24 client variants and 26 server tags not in
the 1207 flattened catalog; the complete lists and fields are in
[PROTOCOL.md](PROTOCOL.md#build-2026121602-enum-rescan). The ground-item
additions are `portal_ground_item` (realm, id, maker, portal, reverse),
`throw_ground_coins` (realm, coins) and `take_ground_items` (realm, claims);
`creative_stack` (item, count) is also explicit in the 1602 serializer. The
local `server.py` logs and ignores the three ground variants and
`creative_stack` explicitly pending their semantics. Emission frequency,
authority and partial-take semantics are **UNKNOWN**. The `PBGRND` (ground
ledger), `PBCHST` (channel chat), `PBMOTN` (pose/motion) and `PBFRTV`
(mirror capability) v4 latches are verified statically; see the nonce-tag notes
below.

The v4-record nonce tags still exist, but are built as 64-bit immediates
(reversed in the instruction encoding), so a plain string search for e.g.
`PBGRND` fails. Verified compares:

- `PBMOTN\0\x03` at file `0x349153`; `PBMOTN\0\x04` at `0x34dae6`. The v4
  match at `0x14034f649` executes `mov byte ptr [rax+0xb94a], 1`.
- `PBGRND\0\x04` at `0x174f62`; on match it executes
  `mov byte ptr [rsi+0x4c9f], 1` (ground ledger ready).
- `PBCHST\0\x04` at `0x340be9`; on match it executes
  `mov byte ptr [rax+0xb982], 1` (channel-chat latch).
- `PBMOBS\0\x03` at `0x369c97`, plus other `PB...` constants throughout
  `.text`.

The 1602 pose builder compares `[rdx+0xb94a]` at `0x1403b7866` and branches at
`0x1403b786d` (`75 0e`); the PBMOTN v4 handler stores 1 in that byte. As in 1207,
the +1 `pong` reply is what enables the ground ledger, `pose_motion`, mob frames,
channel chat and mirror capability (`PBFRTV\0\x04` writes `client+0x8568` at
`0x14034C3F0`). A live 1602 client sent 89 distinct PB tags; the local server's
echo list (`PBHEAR\0\x01`, `PBPCLK\0\x01`, `PBTEST\0\x03`,
`PBMUSE\0\x01`) matched the observed echo-only tags, and every other odd PB tag
received +1.

## Message inventory check

The inventory below is a historical 1207 observation. We decoded the two
publicly linked `1207` join/leave logs at the pinned commit, reassembling
framed JSON separately in each direction. All 36 listed
client → server types appear in that direction. The 40 server → client types
match except the document lists `bed_claim` while the log contains
`bed_claims`. The lists below are **presence in those logs only**, not a
complete protocol schema or an assertion of exclusive direction. Our separate
captures also contain `portal_lead` and `portal_opened` server → client.

Client → server: `client_info`, `clock`, `edit_blocks`, `find_bottle`,
`get_auction`, `get_bed_claims`, `get_block_snapshot`, `get_chests`,
`get_furnaces`, `get_ground_items`, `get_hung_pictures`, `get_paintings`,
`get_player_head_look`, `get_player_heads`, `get_progress`,
`get_realm_props`, `get_shared_books`, `get_signs`, `get_vehicles`,
`hello`, `join`, `leaving`, `list_realms`, `living_mobs`,
`lookup_dimensions`, `milestone`, `outfit`, `ping`, `portal_lead`,
`portal_opened`, `pose_motion`, `publish_head_look`, `save_progress`,
`shop_ask`, `vitals`, `wearing`.

Server → client: `auction_board`, **`bed_claims`**, `block_snapshot_cells`,
`blocks_changed`, `chests`, `clock`, `dimension_added`,
`dimension_directory`, `dimension_entries`, `dungeon`, `friends`,
`friends_page`, `furnaces`, `grave_owned`, `ground_items`,
`hung_pictures`, `joined`, `mob_roles`, `name_styles`, `operator`,
`outfits`, `painting_shared`, `player_head_look`, `player_heads`,
`pong`, `poses`, `poses_moving`, `progress`, `progress_saved`,
`realm_props`, `realms`, `recent_paintings`, `roster`, `shared_book`,
`shop_state`, `signs`, `styled_chat`, `vehicles`, `wearing`,
`welcome`.

The external project's source, public log data and asserted live-test results
are evidence of different kinds; matching a name or shape does not independently
verify the live test, server authorization or unobserved messages.
