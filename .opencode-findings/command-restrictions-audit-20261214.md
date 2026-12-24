# Command restriction audit - published COMMANDS.md, build 2026121207

Target of every address: installed `Pebble.exe` 2026121207, 40,893,440 bytes,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Published document audited: `docs/COMMANDS.md` at remote main
`bdb46909644a24ed3c4fe0151428143a9d7bf0b1`, publication worktree
`C:\Users\User\AppData\Local\Temp\opencode\pebble-public-docs-20261214`
(published copy SHA256 `A5EB4F2C...AD1A`; the local draft `docs/COMMANDS.md` is a
different, longer file, SHA256 `1B9C471F...F3736`, and was NOT the audited document).

Method: offline static evidence reuse. I read the per-command reports under
`.opencode-findings/command-1207-*.md` (and `_re/commands-1207/` duplicates), the two
independent review files `command-review-1207-first-pass.md` and
`command-review-1207-lostbooks-fly.md`, the inventory `command-inventory-1207.md` and
the dispatch manifest `command-dispatch-1207.md`. No debugger attach, no client or
service restart, no live command test, no save/profile/world access. Nothing was
edited or published.

**In-game verification: NONE exists.** Every statement below is static. Where the
published doc says "the help describes intended behavior", that is exactly right:
help text is not evidence of availability. Status values used in the matrix:
`PROVEN` = exact branch/instruction identified; `PARTIAL` = only handler or only arm
examined, outer path not traced; `ROUTING` = only the shared realm/session branch,
no command-specific gate; `UNKNOWN` = evidence insufficient.

The published document documents only (a) the 78-entry built-in help table and
(b) the thirteen-name multiplayer table at `0x142218348` (array A). It does not list
array B (`/visit /tp /gamemode /op /deop /kick /ban /unban /time /weather`) or the
commands proven outside the help table. Those are covered below in section 3/5
because the user's question is about all multiplayer commands.

---

## 1. Shared gate families (read this first)

A "Restricted by" cell below often names one of these. Addresses are 1207 VAs.

| id | gate / field | exact evidence | what is proven |
|---|---|---|---|
| G-REALM | realm/session key `client+0x39c8` (`-1` = none) | `0x14006880a cmp dword ptr [rsi + 0x39c8], -1` / `0x140068811 je 0x140069e7e` | selects the local chain vs the connected/session chain. It is a routing branch, not a permission check. Many local-only commands (`/fire`, `/waterfx`, `/worldkind`, `/bonus`, `/glassfx`, `/chime`, `/fireflies`, `/spawnpoint`) are only reachable on the `== -1` side; `/back` only on the `!= -1` side. Exact meaning of `0x39c8` beyond the `-1` sentinel: UNKNOWN. |
| G-SESS | session byte `client+0xee10 != 0` | `0x140068f34 cmp byte ptr [rax + 0xee10], 0` / `0x140068f3b je 0x14006943a` | shared session/world flag (set on entering a world, 0 on leave). Semantics documented as UNKNOWN in the reports. |
| G-TESTPRED | predicate `0x1411b0390(client+0x680)` | `0x140068f49 call 0x1411b0390` / `0x140068f50 je 0x14006943a`; predicate body `0x1411b0390`-`0x1411b04f3` | returns true only in the private `.creative-test:` state: `[client+0x3790] == 1` (`0x1411b0399`, via base+0x3110), realm locks `0x3791/0x3793 == 0`, pending slots `-1`, and realm name prefix `.creative-test:` (`0x1411b049d`). Used both as a route and as an enable condition. |
| G-DENY | deny-list `0x1411e3780` | call `0x1400693e6`; result 0 -> `0x140069478` prints `0x141f439e3` (98 bytes: `That command is unavailable in the connected test realm. /test returns you to your previous realm.`) | default is allow (`0x1411e3780 mov al,1`). Explicitly denies `/dim`, `/tpa`, `/msg`, `/new` (length 4), `/newworld`, `/tpaccept` (length 9), `/regen` (length 6). Reached only on the test-realm routing branch; the exact session condition is UNKNOWN. |
| G-OP | operator/session byte `client+0x5ec8` (+ `client+0x5eca`) | `0x140068b9a movzx ecx, byte ptr [rdx + 0x5ec8]` / `0x140068ba1 cmp cl, 1` / `0x140068ba6 cmp byte ptr [rdx + 0x5eca], 0`; writer `0x1402aa59a` (PBPTSH.4 payload), `0x5eca` writer `0x1402acb9f` (PBMODE.4); cleared `0x14032772f` | server-delivered permission/mode bytes. `!= 0` is required for `/op /deop /tp /gm /gamemode /teleport`; `== 1` AND `0x5eca != 0` for `/kick /ban /unban`. Exact semantic (operator level vs game mode) is UNKNOWN; the server decides. |
| G-OWNER | owner/test byte `client+0x3790` | reader `/test` `0x14014c86c`; sole writer `0x1402acc49 mov byte ptr [rax + 0x3790], 1` (PBTEST.4 arm `0x1402a9cbe`); help line read `0x140069999` | server-delivered "this client may use the private test realm" byte. Message text says "server owner"; the identity is inferred from the message, not proven. |
| G-MIRROR-CAP | mirror capability `client+0x3bc0` | sole writer `0x1402acc66 mov byte ptr [rax + 0x3bc0], 1` (PBFRTV.4 arm); readers `/tpa` `0x1400df829`, `0x1400dff0b`; `/visit` `0x14006a08c`; help display `0x1400698e5`; friends panel `0x1402c83e8`, `0x1402c545d` | server-granted Magic Mirror capability. It is NOT set by `welcome.mirror`. |
| G-MIRROR-ITEM | inventory count of item `0x1f4` (`magic_mirror`) | `0x14107cd10(client+0x6d50, 0x1f4)` at `/home` `0x140069d75`, `/tpa` `0x1400df83d`, `0x1400dff1f`, friends panel `0x1402c83fd` | client-side item check. `0x1f4 = magic_mirror` is statically corroborated (item record `0x1410b474a`; name strings `0x142204be3`/`0x142204bef`), not runtime-verified. |
| G-PBDMSG | private-message latch `client+0x6211` | `/message` `0x14006962b`/`0x140069632`; `/r` `0x14006b441`/`0x14006b448`; writer `0x1402acbd2 mov byte ptr [rax + 0x6211], 1` (PBDMSG v4) | server capability latch for direct messages. |
| G-SPECTATE | spectator/chat byte `client+0x3788` | non-slash chat gate `0x140038e7f cmp qword ptr [rax + 0x3788], 0` / `0x140038e87 je 0x14003e35d`; notice `You are spectating, unseen: /gamemode 0 to chat.` | gates ordinary (non-slash) chat. It is NOT proven to block slash commands; `/particle` etc. reachability while spectating is UNVERIFIED. |
| G-PERM3878 | permission-like byte `client+0x3878 == 1` | `/time`/`/weather` realm block `0x140068ec0`; handler `0x1400de025`/`0x1400de7c9`; help line `0x1402f2fc0` | gates the realm-wide time/weather form. Exact meaning UNKNOWN (operator-like flag is plausible). |
| G-SEND | message-send helper `0x1411a1a70` | `0x1411a1a79` (`0x33c0 == -1`), `0x1411a1a82` (`0x5b96 == 0`), `0x1411a1a9f` (`0x3108`), `0x1411a1ac5`/`0x1411a1ace` (realm `.creative-test:`), `0x1411a1ad8` (`0x5849`), `0x1411a1b8e` (outgoing slot `0x32f0 == -1`) | transport/session gates, not privilege checks. Meanings partly UNKNOWN. |

Server authority: `/op /deop /kick /ban /unban /gamemode /time /weather /realm /tpa /msg`
are client-intercepted and sent as protocol messages. The client-side bytes above only
decide whether the request is sent. **Server-side authorization is not statically visible
and is UNKNOWN for every one of them.**

---

## 2. Multiplayer name table (the 13 published names)

| Command | Restricted by | Exact evidence | Status |
|---|---|---|---|
| `/help` | none command-specific; extra help entries filtered by G-TESTPRED | handler `0x14007d9c0`; `0x14007d9f0 add rcx,0x680` / `0x14007d9f7 call 0x1411b0390` / `0x14007da3c cmp byte ptr [rsp+0x37],0` / `0x14007da41 je 0x14007dc40` | PROVEN handler; outer routing PARTIAL |
| `/leaderboard` | none at the command arm; the opened menu has a server-state gate (not reviewed here) | arm `0x1400699e5`-`0x140069a64` opens menu id `0x14`; no `0x3790/0x3bc0/0x3bc8/0x5ec8` read in the arm | PARTIAL |
| `/friends` (+ `/friend`) | dispatch none; panel requires a session/realm (`0x39c8 != -1`) unless a dev build, mirror OR item for its teleport/visit button, G-PBDMSG for its message button | dispatch `0x140069a99` (plain constant store); `0x1401ab20a`-`0x1401ab21b` session/dev check; `0x1402c83e8`-`0x1402c8404` mirror OR `0x1f4`; `0x1402c759b`/`0x1402c7e76` read `0x6211` | PROVEN panel gates |
| `/home` | realm discriminant `client+0x3bc8 == 1` (Hall; high-confidence inference) OR inventory `0x1f4`; G-MIRROR-CAP is NOT consulted | `0x140069d61 cmp dword ptr [rsi+0x3bc8],1` / `0x140069d68 je 0x140069d87` / `0x140069d6a lea rcx,[rsi+0x6d50]` / `0x140069d71 mov dx,0x1f4` / `0x140069d75 call 0x14107cd10`; failure message `0x141f43877` | PROVEN gate; Hall meaning inferred |
| `/list` | none found | arm `0x14006bdf2`-`0x14006bf62` reads only roster `0x55a8/0x55b0` and chat Vec `0xddd8/0xdde0` | PROVEN arm |
| `/realm` | no privilege/gamemode/mirror in the arm; lookup send needs `client+0x577c != 0` and name <= 0x40; join routine needs realm locks `0x3791==0`, `0x3793==0`, pending slots `0x3cc0/0x3c80/0x3ca0 == -1`, action state `0x16a8 == 2`, `0xee10` | arm `0x14006b530`; lookup `0x1400dbed1`/`0x1400dbed8`; join `0x14029be8a`/`0x14029be97`/`0x14029bf16`-`0x14029bfb9` | PROVEN arm; outer dispatcher UNKNOWN |
| `/msg` (+`/message`) | G-PBDMSG | `0x14006962b cmp byte ptr [rsi+0x6211],0` / `0x140069632 je 0x14006b785`; failure text `0x141f437d1`; writer `0x1402acbd2` | PROVEN |
| `/r` (+`/reply`) | G-PBDMSG; last DM peer `client+0x5e98 != -1`; non-empty text | `0x14006b441`/`0x14006b448`; `0x14006b44e cmp qword [rsi+0x5e98],-1` / `0x14006b456 je 0x14006c119`; `0x14006b48c test rdi,rdi` / `0x14006b48f je 0x14006c2d5` | PROVEN |
| `/tpa` | G-MIRROR-CAP OR G-MIRROR-ITEM; then target/friends-list gates; G-DENY may print the test-realm message | handler `0x1400df829`-`0x1400df844`; queue helper `0x1400dff0b`-`0x1400dff26`; mirror message `0x141f3c3a2` | PROVEN handler; outer UNKNOWN |
| `/tpaccept` | pending request `client+0x3b38 != -1`; then G-SEND | `0x1402c96be cmp dword ptr [rcx+0x3b38],-1` / `0x1402c96c5 je 0x1402c990a`; send gates `0x1411a1a79`+ | PROVEN handler |
| `/mute` | self gate only, and only when connected: `0x39c8 != -1` and typed name == own name | `0x1402cc18a cmp dword ptr [rsi+0x39c8],-1` / `0x1402cc191 jne 0x1402cc1fd`; compare `0x1402cc1fd`-`0x1402cc227`; message `0x1402cc2f0` (`0x141f43f4b`, 24 bytes) | PROVEN |
| `/unmute` | same self gate (shared `sub_1402cbfb0`); no privilege/mirror/realm gate | same addresses | PROVEN |
| `/clearchat` | none | `0x140068671`-`0x1400687fe` reads no permission/mirror/owner/mode latch; the `0x39c8` check at `0x14006880a` is after this branch | PROVEN |

---

## 3. Operator / admin command set (help + local audit; not all in the published MP table)

| Command | Restricted by | Exact evidence | Status |
|---|---|---|---|
| `/op` | G-OP `!= 0`; test-realm branch; G-SEND | `0x140068b9a`-`0x140068bef`; test realm `0x140068ccd`-`0x140068d16`; send gates `0x1411a1a79`-`0x1411a1b39` | PROVEN client gate; server authorization UNKNOWN |
| `/deop` | G-OP `!= 0` (no `0x5eca` requirement) | same block; `/deop` compare `0x140068cb4` | PROVEN |
| `/kick` | G-OP `0x5ec8 == 1` AND `0x5eca != 0` | `0x140068b9a`-`0x140068bad`; failure text `0x141f43762` | PROVEN |
| `/ban` | G-OP `0x5ec8 == 1` AND `0x5eca != 0`; no test-realm bypass | same; arm jumps to `0x14006930c` at `0x140068be8`, before the `.creative-test:` check | PROVEN |
| `/unban` | G-OP `0x5ec8 == 1` AND `0x5eca != 0`; in test realm the generic toast `Leave the private test realm with /test first.` applies | same; `0x140069d42` / `0x141f4517c` | PROVEN |
| `/gamemode` (+`/gm`) | operator intercept G-OP `!= 0` (else the text is forwarded to the server); test-realm branch routes `/gamemode`/`/gm` to the generic path, other operator commands to the leave toast; no-arg uses `0xee11`; ordinary chat is gated by G-SPECTATE | `0x140068b9a`; `0x140068ccd`-`0x140068d16`; `0x1400692b9`; `0x140069c26` (`0xee11`); `0x140069c2f`-`0x140069c4d` (tag `0x4b` send); `0x141f4517c` | PROVEN client routing; server-side mode permission UNKNOWN |
| `/tp` (+`/teleport`) | player/home form only in G-OP operator block; `x y z` local form is an alias; handler state gates (busy action slots, realm locks, current realm, `0x275b`, `0xee10 == 1`, not dead) | operator compare `0x140068c12`-`0x140068c1c`; `/teleport` `0x140068d41`; handler checks `0x1400690b9`-`0x140069141`; failure `Finish the current action before teleporting.` `0x141f45116` | PROVEN |
| `/time` (+`/day`, `/night`) | local handler: no per-command gate (`0x14007eca0`); realm-wide form: G-OP `!= 0`, G-PERM3878 `== 1`, connected realm + permission record + helper `0x1411a8390`, plus the handler chain below; `/day`/`/night` require `0x5ec8 == 1` | `0x140068e7f` (`/day`,`/night`), `0x140068eb2` (`/time`,`/weather`), `0x140068ec0` (`0x3878`), `0x140068ec9`-`0x140068ee9`; handler `0x1400de014`-`0x1400de326` | PROVEN branches; whether the local form is reachable while connected is UNKNOWN |
| `/weather` | realm-wide form: same G-OP/G-PERM3878/connected-realm gates, permission record + helper `0x1411a8390`, handler gates; local form `0x140181f20` has dimension checks (`0x7fe0`) only | `0x140068eb2`/`0x140068ec0`/`0x140068ed1`/`0x140068ee2`; handler `0x1400de7b8`-`0x1400de97e`; local `0x140181f6f cmp qword ptr [rdi+0x7fe0],-1` | PROVEN |

`/day` and `/night` are hidden `/time` subforms (`0x140068e7f`). The 15-byte
`.creative-test:` bypass at `0x140068ce8`-`0x140068d16` is a private-test-realm branch,
not an ownership proof.

---

## 4. Built-in help table (the 78 entries, collapsed per command)

| Command (help idx) | Restricted by | Exact evidence | Status |
|---|---|---|---|
| `/new [world]` (1), `/new dimension [seed]` (2), `/new dimension pack` (3), `/new boss` (6) | test-realm routing: G-DENY classifies these false and can print the test-realm message; no owner/mirror read in the handler range | `0x140069478` -> `0x141f439e3`; no `0x3790`/`0x3bc0` in `0x140072e00`-`0x140079400` | PROVEN predicate; realm precondition UNKNOWN |
| `/new dungeon` (4), `/new village` (5) | G-TESTPRED, `0xee10 == 1`, G-TESTPRED again, not dead (`0xe6e2 == 0`), `0x3768 == -1`, `0x2780 == 2` | handler `0x140076700`: `0x14007673b`, `0x140076744`, `0x140076751`, `0x140076761`, `0x14007676e`, `0x14007677b` | PROVEN checks; meanings of `0x3768/0x2780` UNKNOWN |
| `/new loot` (7) | same as `/loot` | shared handler `0x1411cf6a0` | PROVEN handler |
| `/loot` (8) | none found (no privilege/gamemode/realm/mirror/owner read); only argument and placement gates | `0x1411cf6a0`-`0x1411d0207`; token/family/tier/mode branches at `0x1411cf742`-`0x1411cff1d` | PROVEN handler |
| `/create` (9) | none found in the create call tree; the live-creative whitelist `0x1402f3010` is not called | `0x14010fce0`; capstone scan of the tree for gate fields found zero references | PARTIAL ("usable in every mode" strongly indicated, not runtime-verified) |
| `/dim random` (10) | same as `/new dimension` | `0x14006a51c` -> `0x140076fe0` | PROVEN routing |
| `/dim seed` (11), `/dim hall` (13) | no privilege/mirror/gamemode in `0x1400781f0`; realm-directory presence; `/dim hall` join uses the realm join routine (locks/pending state) | `0x1400781f0`; directory lookup `0x1402732bc`-`0x1402732df`; join gates in `/realm` row | PROVEN arm; join state PARTIAL |
| `/dim home` (12) | is `@back`, so it inherits `/back`'s gates (joined session, recorded death, same realm) | see `/back` | PROVEN alias |
| `/worldrules` (14) | no privilege/gamemode/mirror; realm slot `0x7fe0` selects Home vs dimension output only | `0x14006b7b1`; `0x14006b7b1 cmp qword [rsi+0x7fe0],-1` / `je 0x14006c2bb` | PROVEN |
| `/mats` (15) (+`/materials`, hidden `/mats find`) | none found | `0x14006b688`; no gate-field read in handler range; `/mats find` compare `0x14006b69d` | PROVEN handler |
| `/seed` (16) | none; only realm routing selects the seed source | `0x14006a86a`; `0x14006a87c`/`0x14006a884`, `0x14006a88f`/`0x14006a897` | PROVEN |
| `/reload` (17) | G-SESS and G-TESTPRED in the connected branch; in-progress slot `0x6ce0 != -1`; also reachable via `0x39c8 == -1` route `0x140069e7e` (corrects the worker report) | `0x140068f34`-`0x140068f50`; `0x140064f1c cmp dword [rcx+0x6ce0],-1`; `0x14006880a`/`0x140068811` | PARTIAL; actual reachability UNKNOWN |
| `/gamemode` (18) | see section 3 | | PROVEN routing |
| `/time set` (19), `/time add` (20) | see section 3 | | PROVEN branches |
| `/give` (21-22) | none of its own; the `live world` messages are from `sub_1402f3010`, not `/give` | `sub_14007b240`; no read of `0x5ec8/0x3790/0x3791/0x3793/0x3bc0/0x39d8/0x39e0/0x39c8/0x3878`; helpers scanned only in part | PARTIAL |
| `/wear` (23) | none in handler `sub_140080220`; outer dispatcher NOT inspected | `0x140080237` argc only | PARTIAL; outer gate UNKNOWN (review caution) |
| `/trim` (24) | none in handler `0x14007f590`-`0x1400801a0`; outer dispatcher NOT inspected | capstone scan for `0x3790/0x3791/0x3793/0x3bc0` = zero hits | PARTIAL; outer gate UNKNOWN |
| `/tp` (25) | see section 3 | | PROVEN |
| `/kill` (26) | no privilege/gamemode/realm/mirror; dead flag and hurt cooldown handled | `0x14006eaf0 cmpb $0,0xe6e2(%rax)` / `0x14006eaf7 jne`; `0x14006eb02 movl $0,0xe684(%rax)`; callee `sub_1401fe480` re-checks | PROVEN |
| `/back` (27) | requires a joined session: only dispatched when `0x39c8 != -1`; recorded death origin; recorded realm == current realm; no privilege/gamemode/mirror | `0x14006880a`/`0x140068811`; `0x14006e7c6 cmp rax,-2` / `0x14006e7ca jne 0x14006edc7`; realm compare `0x14006ff4c`-`0x14006ffb5` | PROVEN arm |
| `/clear` (28) | none | `0x14006a138` -> `0x14006c169` -> `0x14107cc80`; callee is straight-line with only empty-vector/zero-purse tests | PROVEN |
| `/summon` (29-30), `/summon frog` (51) | no privilege/gamemode/realm/mirror/owner; `swallow` option requires `0xee11 == 1`, else runs the swallow effect; mob/item argument gates | `0x14006ab20` unconditional match; `0x1400661ab cmp byte ptr [r14+0xee11],1` / `0x1400661b3 je 0x1400661c5` / `0x1400661c0 call 0x140f0a600` | PROVEN handler |
| `/pig` (31) | none privilege/gamemode/realm/mirror; pig proximity 32 blocks | `0x14006a502` -> `0x14006c0a0`; handler `0x140079280`; `0x140079653 je 0x1400797a4` (32.0 at `0x141f1992c`) | PROVEN |
| `/goto` (32) | none; coordinate parse and entity proximity 48 blocks | `0x14006a747` -> `0x14007d500`; `0x14007d550 jne 0x14007d74a`; `0x14007d5ed je 0x14007d794` | PROVEN |
| `/heal` (33) | no command-specific gate; generic G-SESS/G-TESTPRED/deny-list routing (deny-list allows by default) | `0x14006fe97`; gates `0x140068f34`/`0x140068f41`; deny-list `0x1400693e6` | PROVEN routing; callee not audited |
| `/crystal` (34) | none; argument and world-placement checks only | `0x14006c5ed`-`0x14006dbae` reads only `0xe620`, `0x88f0`, `0xea20` | PROVEN |
| `/bonus` (35) | none command-specific; only reachable on the `0x39c8 == -1` side | `0x14006a180` -> `0x14006cdf4`; routing `0x14006880a`/`0x140068811` | PROVEN arm |
| `/mana` (36) | none specific; session-level branches in front of the local chain | `0x14006a77b` -> `0x1400700c8`; reads only `0x6ea8`, `0xede8`, `0xe680` | PROVEN handler |
| `/pickup` (37) | argument count and kind token only | `0x14006ca2a`; `0x14006ca37 cmp qword [rsp+0x40],0` / `0x14006ca3d je` | PROVEN arm |
| `/damage` (38) | argument parse; damage function guards dead and cooldown | `0x14006c4bd`-`0x14006c5c9`; `0x1401fe4e4 cmp byte [rcx+0xe6e2],0` / `jne`; `0x1401fe4f1 movss xmm0,[r15+0xe684]` / `0x1401fe500 ja` | PROVEN |
| `/effect` (39) | none specific; general chat-input gates (`0xee16` latch at `0x14003b70c`, meaning UNKNOWN) | arm/handler `0x140063cf0`; no gate-field read | PARTIAL |
| `/particle` (40) | none specific; runtime particle enable globals; spectator chat UNVERIFIED | dispatcher flat chain; emitters check `[0x141e81270]` and `[0x141e811a0]` | PARTIAL |
| `/anims` (41) | no command-specific gate; generic session routing | arm `0x6f280`, handler `0x80600`; no gate-field read | PARTIAL |
| `/setblock` (42) | no privilege/gamemode/realm/mirror; world-coordinate bounds only | handler `0x140074dd0`-`0x140075590`; `0x14007503a`-`0x140075077` bounds | PROVEN handler; callees UNKNOWN |
| `/fill` (43) | no command-specific gate; generic session routing | handler `0x140079ee0`; no `0x3790/0x3bc0/0x5ec8/0x39c8` read | PROVEN handler |
| `/structure` (44) | no privilege/gamemode/mirror; G-DENY allows it | `0x14006b1d8` -> call `0x14006e7b0`; deny-list len-9 arm `0x1411e388e`-`0x1411e38c7` | PROVEN |
| `/newdungeon` (45) | same as `/new dungeon` | `0x140076700` | PROVEN checks |
| `/dungeon` (46) | no privilege/mirror/operator/gamemode in examined range; test-realm message; realm/state `0x8e48` | handler `0x1400ef820`-`0x1400f8000`; dispatcher `0x140068fd0`; `0x1400f0ce1` | PARTIAL |
| `/fossil` (47) | no command-specific gate; generic session routing; local only | no `0x3790/0x3bc0/0x5ec8/0x39c8/0xee10` in handler region | PARTIAL |
| `/sea` (48) | none in arm/handler; outer session gate NOT audited | arm `0x14006ca0b`; handler reads only position/pose/`0xe6dd` | PARTIAL |
| `/grow` (49) | none in arm; shared dispatcher gates on the way in | arm reads only `0xe628..0xe630`; generic `0x140068f34`/`0x140068f49` | PARTIAL |
| `/chests` (50) | none | `0x140054486` argc; `0x1400548bd`-`0x14005490b` shape; `0x140054952` on/off | PROVEN |
| `/frog` (52) (+`/frogs`) | none | `0x14006a78f` / alias `0x14006a204` -> `0x14006e78c`; no gate-field read in `0x14007ae80`-`0x14007b22f` or `0x1408e23f0`-`0x1408e29ae` | PROVEN |
| `/snowman` (53) | none specific; per-entity state checks | handler `0x140067970`-`0x1400685e0`; `0x140067ab3`; `0x1408fa844`-`0x1408fa84b` | PROVEN handler |
| `/trader` (54) | none (no privilege/gamemode/realm/mirror/owner read) | dispatch/`0x14006cbc5`-`0x14006cd21`; handlers `0x1408e8680`-`0x1408e99a0` | PROVEN |
| `/fireflies` (55) | realm routing only (`0x39c8 == -1`); no privilege/gamemode/mirror/owner | `0x14006880a`/`0x140068811`; arm `0x14006c133`-`0x14006c145`; handler `0x1400756c0`-`0x1400758f0` | PROVEN routing |
| `/bugs` (56) | none specific; only argument and weather/daylight update gates | dispatcher compare; update `0x1408c4610`, `0x1408c524f`/`0x1408c5276` | PROVEN handler |
| `/glassfx` (57) | realm routing only (`0x39c8 == -1`); no privilege/mirror/gamemode; `0x7fe0` read in `run` path | `0x14006880a`/`0x140068811`; `0x14005238c cmp qword ptr [rbx+0x7fe0],-1` | PROVEN routing |
| `/chime` (58) | realm routing only (`0x39c8 == -1`); no privilege/gamemode/mirror; syntax/argc | `0x14006880a`/`0x140068811`; `0x140051d7c`, `0x1400523d6` | PROVEN routing |
| `/music` (59) | none; `play` needs a non-empty track collection | `0x14006a1b5` -> `0x14006dbc0` -> `0x1400819b0`; `0x14008215f`-`0x1400821df` | PROVEN |
| `/birds` (60) | none; local | `0x14006d363`-`0x14006d36b` unconditional call; handler touches `0xd918` | PROVEN |
| `/spawnpoint` (61) | realm routing only (`0x39c8 == -1`); no privilege/gamemode/mirror | `0x14006880a`/`0x140068811`; arm `0x14006a391`-`0x14006a4cf` | PROVEN routing |
| `/newworld` (62) | zero arguments; G-DENY explicitly denies it; connected length table; no owner/mirror | `0x14006a2e7`/`0x14006aa75`; deny `0x1411e388e`-`0x1411e38a6`; length table `0x14006980d` | PROVEN |
| `/regen` (63) | same as `/newworld` | `0x14006aa75`; deny `0x1411e39b9`-`0x1411e39cf` | PROVEN |
| `/fly` (64) | handler requires `0xee11 != 0`; mode-apply sets `0xee11` for mode bytes 1 and 2 (0 clears); outer gates unverified | `0x14006e3b3 cmp byte ptr [rsi+0xee11],0` / `0x14006e3ba je 0x14006e99a`; message `0x141f36b24` `§cYou can only fly in creative.`; `0x1402aa730`-`0x1402aa748`, `0x140268d09`-`0x140268d1e` | PROVEN handler; outer UNKNOWN (review) |
| `/weather` (65) | see section 3 | | PROVEN |
| `/book` (66) | none of its own | `0x14006e336`-`0x14006e370`; reads only `0xe910`, `0x6d50` | PROVEN |
| `/tossbook` (67) | no privilege/gamemode/mirror/owner; book-specific checks | `0x14006e336`-`0x14006e349`; helper `0x1401d90f0`, checks `0x1401d9104`/`0x1401d9112`/`0x1401d911a` | PROVEN |
| `/portals` (68) | no privilege/owner/mirror/realm/gamemode in arm; outer `0xee16` (`0x14003b70c`) and `0x39c8` routing only | arm `0x14007062c`-`0x14007074a`, `0x1400710c9`-`0x1400710e1` | PARTIAL |
| `/lostbooks` (69) | no privilege/gamemode/realm/mirror in handler prologue `0x140149250`-`0x14014932f`; dispatcher/session gating UNKNOWN | literals `lostbook`/`lostbooks` at `0x14006a9d4`-`0x14006a9f8`, `0x14006b1ab`-`0x14006b1ca` -> `0x14006dbae` | PARTIAL |
| `/locate` (70) | no gate between name compare and handler; argument/kind only; local | `0x14006ad76 je 0x140071555`; `0x140071555` argc; usage `0x140072242` | PARTIAL (works in multiplayer/mirror realms UNKNOWN) |
| `/findblock` (71) | no gate in arm/body; callees not audited | `0x14006ab0b` arm; reads only `0xe628`, `0xe630`, `0x9564`, `0x88f0` | PARTIAL |
| `/say` (72) | none in arm | `0x14006a5d8`-`0x14006a68f`; no `0x3790/0x3bc0/0x3bc8` or gamemode read | PROVEN arm |
| `/clearchat` (73) | see section 2 | | PROVEN |
| `/leaderboard` (74) | see section 2 | | PARTIAL |
| `/auction` (75) (+`/ah`, `/auctions`) | no dispatch gate; UI gate on connection/realm/account at `0x14033953c` and `0x140340c32` (semantics partly UNKNOWN) | dispatch `0x1400695f2` -> `0x140069a6e` (menu `0x11`); UI `0x14033953c`-`0x1403395a2`; message `Auction House is unavailable.` `0x141f4853e` | PROVEN dispatch; UI gates PARTIAL; server permission UNKNOWN |
| `/shop` (76) | no dispatch privilege gate documented; server-shop availability `client+0x6208 == 1` and pending `0x5e60 != -1`; world-shop opening-hours time gate; realm scoping only | `0x140331b68 cmp byte ptr [r12+0x6208],1` / `jne 0x140331cc0` (`The shop isn't on this server yet.` `0x141f45b51`); `0x1400d5d6c` hours; no explicit realm check | PARTIAL; server enforcement UNKNOWN |
| `/friend` (77) (+`/friends`) | see `/friends` in section 2 | | PROVEN panel gates |

---

## 5. Commands outside the help table (documented in the local audit; published doc mentions some in observations)

| Command | Restricted by | Exact evidence | Status |
|---|---|---|---|
| `/commands` | alias of `/help`; two arms, connection-state gates; same handler | `0x14006a92f` -> `0x14007d9c0`; `0x14006980d` -> MP list `0x140069870`; gates `0x140068f34`/`0x140068f49` | PROVEN arms |
| `/painting` | G-TESTPRED at `0x14006c1a7` (owner `0x3790 == 1`, realm locks 0, `.creative-test:` realm key) | compare `0x14006a955`-`0x14006a962` -> `0x14006c1a7` `call 0x1411b0390` -> handler `0x1400740e0` at `0x14006c1c0` | PARTIAL (report reconstructed; only compare/gate call independently rechecked) |
| `/fire` | realm routing only (`0x39c8 == -1`); no privilege/mirror/gamemode/owner | `0x14006a7c1` / `0x14006a7c8 je 0x14007111a`; routing `0x14006880a`/`0x140068811`; handler `0x1401349e0` | PROVEN |
| `/waterfx` (+`/wfx`) | realm routing only (`0x39c8 == -1`); no privilege/mirror/gamemode | `0x14006afc8`-`0x14006afe8 je 0x14006cde7`; `/wfx` `0x14006a56a je 0x14006cde7`; handler `0x1400629c0` | PROVEN |
| `/mirror` | no privilege/gamemode/realm/mirror-capability gate; argument-form and slot bounds only | `0x14006ab7c` -> `0x1402dfa60`; gates `0x1402dfa85`, `0x1402dfa91`/`0x1402dfa97`, `0x1402dfa9d`, `0x1402dfb56` | PROVEN handler |
| `/props` | outer UI-state routing `client+0xee16` at `0x14003b6f9`-`0x14003b713` (semantics unproven); handler has no permission gate, only argument validation | top token `0x14006a1da` -> `0x1402e2b60`; handler gates `0x1402e3fd0`-`0x1402e4062` | PARTIAL |
| `/rareloot` | G-DENY allows it; no privilege/gamemode/mirror; local-only | `0x14006a81c`/`0x14006aa24` -> `0x1400d07b0`; deny len-9 arm `0x1411e388e`-`0x1411e38c7` | PROVEN arm |
| `/skel` | no privilege/gamemode/realm/mirror/owner; target must be within 32 blocks | `0x14006a7ae je 0x14006ee27`; finder `0x1400272b0`, distance `0x140027395`-`0x1400273a4`; no-target message `0x141f37215` | PROVEN |
| `/sneak` | no privilege/gamemode/realm/mirror/owner; entity-state filters | `0x14006a251 je 0x14006f0c6`; handler `0x140f76e40`; filters `0x140f76ed4`-`0x140f76f33` | PROVEN |
| `/worldkind` (+`/worldtype`) | realm routing only (`0x39c8 == -1`); no privilege/gamemode/mirror; argument validity | `0x14006cd21 cmp qword [rsp+0x40],0` / `je 0x14006d530`; `0x14006cd35` parse / `0x14006cd3c je` | PROVEN arm |
| `/test` | owner byte G-OWNER `!= 0`; leave path needs `0x3788 != 0`; 12 enter preconditions | `0x14014c86c cmp byte ptr [rcx+0x3790],0` / `0x14014c873 je 0x14014c88b` (message `0x141f3f6d7`); `0x14014c875 cmp qword ptr [rsi+0x3788],0` / `0x14014c87d je 0x14014c89d`; writer `0x1402acc49` | PROVEN gate; owner identity inferred |
| `/testsave` | NOT a command: it is `/test` plus the help text `save the private test realm and return to your previous realm`; help entry gated by G-TESTPRED and `0x3790` | `0x1f37a70` byte run decomposes into `"/test"` + `"save ..."`; help predicate `0x14007d9f0`/`0x14007d9f7` | PROVEN correction |
| `/echo` | not a general alias: separate 4-char arm requiring the literal `slain` | `/say` report section 6; `0x14006a73a` 1207 | PROVEN arm; exact behavior not audited |

---

## 6. Alias / subform resolution

| Alias | Resolves to | Status |
|---|---|---|
| `/commands` | `/help` (same handler `0x14007d9c0`) | PROVEN |
| `/materials` | `/mats` | PROVEN |
| `/frogs` | `/frog` (5-byte exact match `0x14006a204` -> `0x14006e78c`) | PROVEN |
| `/wfx` | `/waterfx` (`0x14006a56a je 0x14006cde7`) | PROVEN |
| `/message` | `/msg` | PROVEN |
| `/reply` | `/r` (6-byte compare `0x14006a05a`) | PROVEN |
| `/auctions`, `/ah` | `/auction` token chain / menu id `0x11` | PROVEN |
| `/tp` | `/teleport` (shared handler `0x1400690b9` for the len-9 form) | PROVEN |
| `/gm` | `/gamemode` (`0x1400690a0` -> `0x1400692b9`) | PROVEN |
| `/worldtype` | `/worldkind` (undocumented alias) | PROVEN alias |
| `/newworld`, `/regen` | `/new world` (shared `0x14006aa75` -> `0x140213d20`) | PROVEN |
| `/dim random` | `/new dimension` | PROVEN |
| `/dim home` | `/back` (`@back`) | PROVEN |
| `/day`, `/night` | `/time` hidden subforms | PROVEN |
| `/lb` | **NOT** `/leaderboard`: it dispatches to the same parser as `/ah` with selector 0; meaning UNKNOWN | PROVEN negative |
| `/shops` | **NOT** a command: prefix artifact; remainder `s` fails the handler length table | PROVEN negative |
| `/echo` | **NOT** an alias: separate arm requiring literal `slain` | PROVEN arm |

---

## 7. Corrections from the review files that this matrix applies

From `command-review-1207-first-pass.md`:
1. VA mapping is section-dependent: `.text` `VA = file offset + 0x140000c00`; `.rdata`
   `VA = file offset + 0x140002400`. Earlier universal-delta statements are wrong.
2. `/trim` class mask `0x8018` at `0x140ea9d27` has bits 3, 4, 15 set, not 11
   (`0x140ea9d43 shr eax,cl`, `0x140ea9d4d and al,1`).
3. The `/summon` completion table is not 36 mob types; it includes a separate `item`
   path (`docs/ENTITIES.md:12-17`).
4. `/wear` and `/trim` outer dispatcher gates remain UNKNOWN; handler-only scans cannot
   establish whole-command availability.
5. `/fire` exclusive-writer claims from one byte pattern are not proof of absence of
   other effects.
6. `/trim` "same trim in another world has a different hashed value" is not proven
   (hash collisions).

From `command-review-1207-lostbooks-fly.md`:
7. The `/lostbooks` worker's `lossbook`/`lossbooks` claim is wrong: `tossbook + 0x00fffff8`
   has a carry producing `lostbook`; the nine-byte case compares the eighth byte then
   `s`. `docs/COMMANDS.md` carries the correction.
8. `/fly`: `0xee11` is the handler flag; mode bytes 1 and 2 set it on the inspected path,
   0 clears it. Outer routing and actual flight behavior are not established.
    The worker's "handled locally in both singleplayer and multiplayer" is not proven.

Already carried in the published document's observations: the `/painting` address
correction (literal `0x14006a955`, compare `0x14006a95f`, branch `0x14006a962`), the
`/reload` route correction (`0x39c8 == -1` reaches the matcher via `0x140069e7e`), and
the `/setblock` `floorf` note.

---

## 8. Coverage and honest gaps

Covered: all 78 help-table entries (collapsed into 68 command rows), all 13 published
multiplayer names, the operator/admin set, and the outside-table commands mentioned by
the published observations or the local audit.

Not established (mark UNKNOWN in any published "Restricted by" column):
- No in-game verification for any command; all gates are static.
- Outer dispatcher reachability for `/wear`, `/trim`, `/lostbooks`, `/realm`, `/sea`,
  `/effect`, `/anims`, `/fly`, `/locate`, `/findblock`, `/portals`, `/dungeon`.
- Callee-internal gates for `/setblock`, `/findblock`, `/give`, `/heal`, `/book`,
  `/tossbook` (partial instruction scans only).
- Server-side permission/authorization for `/op`, `/deop`, `/kick`, `/ban`, `/unban`,
  `/gamemode`, `/time`, `/weather`, `/realm`, `/tpa`, `/msg`, `/tpaccept`, `/auction`,
  `/shop`. The client gates only decide whether a request is sent.
- Exact semantics of `0x5ec8`, `0x5eca`, `0x3878`, `0x39c8`, `0xee10`, `0xee11`,
  `0xee16`, `0x3cc0`, `0x3c80`, `0x3ca0`, `0x275b`, `0x3768`, `0x2780`, `0x577c`,
  `0x6ce0`. Several rows therefore say "field identity UNKNOWN" even when the branch is
  proven.
- Whether the local `/time` form is reachable while connected (`command-1207-time.md`
  lists this as UNKNOWN).
- The `/leaderboard` menu's server-state gate (`command-1207-leaderboard.md` section 3.3)
  was not re-read in this pass.

Rule applied throughout: "no gate found" in a partial path is recorded as
`none found (scope)` / PARTIAL, never as "unrestricted".
