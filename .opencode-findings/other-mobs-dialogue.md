# Other mobs/creatures dialogue check - build 2026121602

Full report: `docs/dialogue/other-mobs.md` (this file is the findings mirror).

Build `2026121602`, SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`.
Read-only PE scan: 3515 `(ptr,len)` string tables / 15029 entries enumerated;
252 sentence-like strings reviewed; whole-binary scans for mob names and
creature onomatopoeia; Capstone xrefs for the frog pools.

## Verdict
- Only other-creature dialogue: frog villager haiku in `src/folk.rs`.
- All 27 dimension mobs, pig, skeleton, red_skeleton, goblin, goblin_mage/mage,
  horse, deer, birds, mawkin, kin, paintling: no dialogue found. Only kind
  names, sound ids, model keys, death-cause labels and debug/UI strings.
- No speech-bubble text system found.

## Frog haiku
Pool A: table file `0x25c6350` (VA `0x1425c7b50`), 10 entries; strings
`0x25c6090`-`0x25c634d`. Pool B: table `0x25c6400` (VA `0x1425c7c00`),
6 entries re-referencing A indices 2,9,6,4,7,1, followed by
`Location(src/folk.rs:441:38)`.
Code: `lea` at `0x140ddf883` -> `0x1425c7b50`, `lea` at `0x140ddfd36` ->
`0x1425c7c00`; same window references `frog_croak` (`0x1425c7bf0`) and
`src/folk.rs` Locations.
Lines (A): Rain taps on my roof / I count every silver drop / Then I fall asleep;
A fly on my nose / I was saving it for lunch / Now it is your turn;
Still pond in moonlight / One small frog forgets to swim / The stars shake with him;
Deep beneath the reeds / A fat snail is going home / I will race him there;
Soft mud on my feet / The whole pond knows where I went / So much for my plan;
You have such long legs / Yet you walk from place to place / Have you tried a hop?;
One leaf on the pond / Big enough for both of us / Leave your boots on shore;
Cold mist on the hill / I sing to the empty sky / Rain sings back to me;
My lunch flew away / I shall sit here very still / Lunch may change its mind;
Green upon the green / I was hiding very well / Then I had to sneeze.

## Dimension mobs (no dialogue)
Names in the kind-name blob `0x25a05ff`. Packed sound-id runs, e.g.
`0x25a0e78` (peeper/bounder, `src/dimmobs/kin.rs`), `0x25a0f1b`
(angler/flyfish/spider/thornback), `0x25a1148` (lurker/potling).
Model keys exist for ghost, potling, angler, angler_pup, flying_fish,
peeper, bounder, thornback, lurker, spiderling, gazer. Debug text only:
`ghost cage at `, `skull winds up at age `, `This Lurker is bound to the dungeon`.

## Other creatures (no dialogue)
pig (`pig_oink`, `pig_squeal sniff hop`), skeleton (`skel_clack rattle scrape`,
`bones_fall`, `skel_death`), red_skeleton, goblin (`gob_grunt cackle talk`),
goblin_mage, horse (`horse_step snort neigh hurt`), deer (`deer_step land chew
stamp snort hurt`), birds (`bird_flap flock chirp peck tok`), mawkin
(`cuddly_snarl chew bite sing screech sting hurt death`), kin, slime,
mimic/snapper, boomkeg/bumper/spikeback/shellback, stone_guardian.

## Limits
Inline `(ptr,len)` immediates not stored in a table could hide a very short
bark; the uncovered inline sentences were reviewed and none was mob dialogue.
Live speaker routing not verified.
