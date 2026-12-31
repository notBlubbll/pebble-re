# 2801 deserializer facts for the new fields

How the 2801 client (`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`)
deserializes the five fields that are new since build 2301. Static analysis of
the generated serde code (Zword decompiles; addresses are the preferred-base
VAs), 2026-12-31. The rule for our server follows each row.

| field | type | missing field | server rule | evidence |
|---|---|---|---|---|
| `ServerMessage::Leaderboard.places` | a sequence of exactly 2 `u32` values | **required** (fails with ``missing field `places` ``) | 2801 clients get `leaderboard` with `places: [0, 0]`; 2301 clients get the frame without `places`, as before | field-identifier deserializer `0x140d9e650..0x140d9f5c8`, FIELDS `0x14373d270` (`rows` `0x14373d260`, `places` `0x14373d264`); the `places` path calls `0x140e96bb0` (requires `Content::Seq`, exactly two elements, each decoded by `0x140d2b530` = `u32`); the missing-field path is `0x140d9ef6e` (string `0x142f04818` = `places`, then the ``missing field `` formatter); `rows` is missing at `0x140d9edf1`; success stores tag `0x63` (99, the 2801 `leaderboard` index) |
| `Location.hub` | `bool` | not required: an absent field is `false` | nothing to send; a 2301 save loads | Deserialize wrapper `0x141ef4610` -> `0x140a25bf0` (name `Location` `0x143738d20`, FIELDS `0x143738d38`, 5 entries); missing-field errors exist only for `realm`, `feet`, `yaw`, `pitch`; at `fn_140a25bf0_location_deser.c:437` the absent case yields 0; the serializer `0x141ef4690` writes `hub` only when `Location+0x34 != 0` |
| `Dim.card` | `Option<..>` (None niche `0xffffffffffffffff` at Dim+0x130) | not required | nothing to send | serializer `0x140ad9d50` writes it only when the niche is not the None value; the deserializer `0x14094ef70` (FIELDS `0x142ede438`, 29 entries) has missing-field errors for 12 fields only: `key, name, seed, kind, gravity, day, hour, sky, fog, poison, ocean, lands` |
| `Dim.parts` | `Option<..>` (None niche `0xff` at Dim+0x170) | not required | nothing to send | same; the handler for field 26 is `0x14094fce5` |
| `Inventory.campfire_fish` | a map-like value at Inventory+0x3c0..0x3d8 (24 bytes, values `u16`, written only when the length is non-zero) | not required | nothing to send | deserializer `0x1408ffdf0` (FIELDS `0x14305c390`, 23 entries): missing-field errors only for `main, backpack, sel, containers, next_id`; the duplicate-field check names `campfire_fish` (`0x142ec0281`, handler 14 at `0x140900330`) |
| `ClientMessage::op_give.data` | `u32`, written only when non-zero | n/a (the client only serializes `ClientMessage`) | accept `op_give` with or without `data` | serializer arm `0x141ee1420` in `0x141ed9980`: `mov ebx,[rsi+0x20]; test ebx,ebx; je skip; lea rdx -> 'data'` (`0x1437371b0`), formatted by `0x140b6de60` as a decimal `u32`; `item` and `count` are `u16` (`0x140b6dfb0` reads a word) |

## Consequence

- A save written by a 2301 client (no `hub`, `card`, `parts`, `campfire_fish`)
  is accepted by a 2801 client with defaults; `ProgressCodec.TaggedBuild`
  stays `2026122301`.
- The `leaderboard` frame is the only frame our server sends whose 2801 shape
  differs; the server sends `places: [0, 0]` to clients whose `hello` build is
  `>= 2026122801` (`GameServer.Features.cs`, `LeaderboardHasPlaces`).

Decompiles cited: `_re/decompiled/zword/2801/` (`fn_140a25bf0_location_deser.c`,
the leaderboard and dim/inventory deserializer dumps).
