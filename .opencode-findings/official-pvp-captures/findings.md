# Official-server PvP traffic in recorded captures

Script: `C:\Users\User\AppData\Local\Temp\opencode\user-launch\pvp_capture_scan.py`
Run: `& 'C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe' 'C:\Users\User\AppData\Local\Temp\opencode\user-launch\pvp_capture_scan.py'`
Exit code: 0 (no I/O errors; `errors=0`)

## Script output verbatim (197 lines)

```
NOTE: every capture line is a JSON envelope with keys t, dir, n, b64 (payload is base64);
      each substring was matched in the raw line OR in the base64-decoded payload (once per line).
CAPTURE_DIR: C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\captures
files_scanned=106 errors=0 raw_substring_line_hits=0 decoded_substring_line_hits=947
=== 1. PER-FILE COUNTS (lines=N always; only non-zero substring counts shown) ===
paintings.jsonl: lines=280
session-20261212-224703.jsonl: lines=0
session-20261212-224733.jsonl: lines=0
session-20261212-224756.jsonl: lines=6855 mob_roles=1
session-20261212-230234.jsonl: lines=4674 mob_roles=1
session-20261212-230752.jsonl: lines=2903 mob_roles=1
session-20261213-004531.jsonl: lines=14526 mob_roles=2
session-20261213-020031.jsonl: lines=0
session-20261213-020309.jsonl: lines=0
session-20261213-022347.jsonl: lines=2929
session-20261213-024435.jsonl: lines=4694
session-20261213-024758.jsonl: lines=2583
session-20261213-025127.jsonl: lines=1982
session-20261213-025320.jsonl: lines=3973 mob_roles=1
session-20261213-025903.jsonl: lines=62309 player_hit=1 player_hurt=1 shots=11 mob_roles=18
session-20261213-032639.jsonl: lines=4683 mob_roles=3
session-20261213-033138.jsonl: lines=58843 shots=3 mob_roles=25
session-20261213-041729.jsonl: lines=8396 mob_roles=6
session-20261213-045607.jsonl: lines=0
session-20261213-050019.jsonl: lines=76297 shots=13 mob_roles=2
session-20261213-102929.jsonl: lines=28479 player_hit=1 player_hurt=4 shots=1 mob_roles=1
session-20261213-104500.jsonl: lines=48796 player_hit=4 player_hurt=1 shots=1 mob_roles=5
session-20261213-105245.jsonl: lines=32566 mob_roles=3
session-20261213-110424.jsonl: lines=5456
session-20261213-152241.jsonl: lines=234719 shots=24 mob_roles=3
session-20261213-193812.jsonl: lines=378214 mob_roles=13
session-20261213-221215.jsonl: lines=223593 mob_roles=2
session-20261214-154537.jsonl: lines=345903 shots=53 mob_roles=10
session-20261214-175048.jsonl: lines=26106 shots=11
session-20261214-175949.jsonl: lines=45865 shots=20 mob_roles=2
session-20261214-181257.jsonl: lines=97140 shots=1 mob_roles=10
session-20261214-205201.jsonl: lines=39670 shots=1
session-20261214-210707.jsonl: lines=15559 shots=2
session-20261214-211217.jsonl: lines=18711
session-20261214-211830.jsonl: lines=7812
session-20261214-213622.jsonl: lines=4898 shots=1
session-20261214-213834.jsonl: lines=19061
session-20261214-214522.jsonl: lines=19117 shots=2 mob_roles=2
session-20261214-215135.jsonl: lines=74822 mob_roles=1
session-20261214-221437.jsonl: lines=1615
session-20261214-221519.jsonl: lines=21706
session-20261214-222153.jsonl: lines=20931 mob_roles=3
session-20261214-222713.jsonl: lines=25300
session-20261214-223442.jsonl: lines=17435
session-20261214-224019.jsonl: lines=2118
session-20261214-224146.jsonl: lines=4873
session-20261214-224848.jsonl: lines=8897
session-20261214-225151.jsonl: lines=12428
session-20261214-225833.jsonl: lines=4
session-20261214-231631.jsonl: lines=0
session-20261214-232321.jsonl: lines=52135
session-20261215-012229.jsonl: lines=836
session-20261215-013757.jsonl: lines=10090 mob_roles=1
session-20261215-014443.jsonl: lines=14665 mob_roles=2
session-20261215-014949.jsonl: lines=4007 mob_roles=3
session-20261215-015357.jsonl: lines=15731 mob_roles=2
session-20261215-020228.jsonl: lines=5287
session-20261215-021006.jsonl: lines=6273
session-20261215-021729.jsonl: lines=4969
session-20261215-022442.jsonl: lines=202486 player_hurt=1 mob_roles=11
session-20261215-033634.jsonl: lines=73544
session-20261215-041354.jsonl: lines=131868 player_hurt=2 shots=2 mob_roles=8
session-20261215-050440.jsonl: lines=37761 mob_roles=1
session-20261215-051529.jsonl: lines=4704
session-20261215-051720.jsonl: lines=20579
session-20261215-053014.jsonl: lines=0
session-20261215-110438.jsonl: lines=30417 mob_roles=7
session-20261215-111724.jsonl: lines=29028 mob_roles=3
session-20261215-113036.jsonl: lines=12061 mob_roles=2
session-20261215-113504.jsonl: lines=71401 shots=2 mob_roles=17
session-20261215-120314.jsonl: lines=20351 mob_roles=1
session-20261215-121058.jsonl: lines=68129 mob_roles=3
session-20261215-123820.jsonl: lines=20782
session-20261215-124628.jsonl: lines=6253
session-20261215-125027.jsonl: lines=2172
session-20261215-125338.jsonl: lines=5329
session-20261215-130108.jsonl: lines=102713 mob_roles=6
session-20261215-134939.jsonl: lines=349284 mob_roles=16
session-20261215-170515.jsonl: lines=33763
session-20261215-172111.jsonl: lines=92137 mob_roles=4
session-20261215-220842.jsonl: lines=18308
session-20261215-221832.jsonl: lines=3391
session-20261215-222048.jsonl: lines=291107 mob_roles=8
session-20261216-004316.jsonl: lines=22929 mob_roles=5
session-20261216-005131.jsonl: lines=22089 mob_roles=8
session-20261216-010031.jsonl: lines=8054 mob_roles=1
session-20261216-010402.jsonl: lines=20228 mob_roles=1
session-20261216-011342.jsonl: lines=14205 mob_roles=1
session-20261216-012029.jsonl: lines=108139 mob_roles=7
session-20261216-021355.jsonl: lines=5519 mob_roles=1
session-20261216-021610.jsonl: lines=7769 mob_roles=1
session-20261216-021842.jsonl: lines=2751 mob_roles=2
session-20261216-021952.jsonl: lines=19240 mob_roles=2
session-20261216-022823.jsonl: lines=3621 shots=5 mob_roles=1
session-20261216-022951.jsonl: lines=37801 player_hit=1 shots=19 mob_roles=6
session-20261216-030629.jsonl: lines=2258 mob_roles=1
session-20261216-031005.jsonl: lines=2419 mob_roles=1
session-20261216-031141.jsonl: lines=7610 mob_roles=1
session-20261216-031501.jsonl: lines=71065 shots=5 mob_roles=5
session-20261216-095955.jsonl: lines=3585 mob_roles=1
session-20261216-100132.jsonl: lines=209491 player_hit=5 player_hurt=103 shots=9 mob_roles=41
session-20261216-114343.jsonl: lines=49442 mob_roles=2
session-20261218-101526.jsonl: lines=75816 combatants=57 player_hurt=46 shots=31 mob_roles=14
session-20261218-105453.jsonl: lines=111761 combatants=40 mob_roles=5
session-20261218-130755.jsonl: lines=299
session-20261220-105744.jsonl: lines=134221 combatants=93 shots=27 mob_roles=26
=== 2. EXAMPLES (up to 4 per substring, file:line, cut to 500 chars) ===
[player_hit] session-20261213-025903.jsonl:25437 raw: {"t": "2026-12-13T03:14:42.458", "dir": "C>S", "n": 134, "b64": "eyJ0eXBlIjoicGxheWVyX2hpdCIsInRhcmdldCI6IjY5OWYwMmEzYzcyOTM4NzE5ZmRiYjc3MWNjYTkyY2M3IiwiaGl0Ijp7ImRhbWFnZSI6NCwiZnJvbSI6WzcxNi44ODUsNjUuNzcyNzgsNzEwLjEwNzY3XSwicmFuZ2VkIjp0cnVlfX0="}
[player_hit] session-20261213-025903.jsonl:25437 decoded: {"type":"player_hit","target":"699f02a3c72938719fdbb771cca92cc7","hit":{"damage":4,"from":[716.885,65.77278,710.10767],"ranged":true}}
[player_hit] session-20261213-102929.jsonl:23127 raw: {"t": "2026-12-13T10:50:40.125", "dir": "C>S", "n": 137, "b64": "eyJ0eXBlIjoicGxheWVyX2hpdCIsInRhcmdldCI6IjhkMjFlNzJhZjU5MjY2MGM5YzY3M2Q3YzkzMDliMDU3IiwiaGl0Ijp7ImRhbWFnZSI6NCwiZnJvbSI6WzE3NS42ODIzNyw2Ny40OTIxMSwtMy41MDk3MDM2XSwicmFuZ2VkIjp0cnVlfX0="}
[player_hit] session-20261213-102929.jsonl:23127 decoded: {"type":"player_hit","target":"8d21e72af592660c9c673d7c9309b057","hit":{"damage":4,"from":[175.68237,67.49211,-3.5097036],"ranged":true}}
[player_hit] session-20261213-104500.jsonl:7436 raw: {"t": "2026-12-13T10:49:28.277", "dir": "C>S", "n": 118, "b64": "eyJ0eXBlIjoicGxheWVyX2hpdCIsInRhcmdldCI6ImIxZmE0MjE4YjkwNTFkYjI5YjM1NWEzOTY1NjNkOWJkIiwiaGl0Ijp7ImRhbWFnZSI6MSwiZnJvbSI6WzE3Ni4yODg4Myw2Ni4wLDMuNDcyNDI1N119fQ=="}
[player_hit] session-20261213-104500.jsonl:7436 decoded: {"type":"player_hit","target":"b1fa4218b9051db29b355a396563d9bd","hit":{"damage":1,"from":[176.28883,66.0,3.4724257]}}
[player_hit] session-20261213-104500.jsonl:7445 raw: {"t": "2026-12-13T10:49:28.447", "dir": "C>S", "n": 117, "b64": "eyJ0eXBlIjoicGxheWVyX2hpdCIsInRhcmdldCI6ImIxZmE0MjE4YjkwNTFkYjI5YjM1NWEzOTY1NjNkOWJkIiwiaGl0Ijp7ImRhbWFnZSI6MSwiZnJvbSI6WzE3Ni4yODg3Nyw2Ni4wLDIuODk0Mjk5XX19"}
[player_hit] session-20261213-104500.jsonl:7445 decoded: {"type":"player_hit","target":"b1fa4218b9051db29b355a396563d9bd","hit":{"damage":1,"from":[176.28877,66.0,2.894299]}}
[combatants] session-20261218-101526.jsonl:305 raw: {"t": "2026-12-18T10:16:09.326", "dir": "S>C", "n": 149, "b64": "eyJ0eXBlIjoiY29tYmF0YW50cyIsInJlYWxtIjp7ImtpbmQiOiJob21lIiwib3duZXIiOiJiODE4OGQzMWU1N2VmOTY5MTkxNGU5YzhjZWU3YjYzYyJ9LCJ0YXJnZXRzIjpbImI4MTg4ZDMxZTU3ZWY5NjkxOTE0ZTljOGNlZTdiNjNjIl0sImNyZWF0aXZlIjpbXX0="}
[combatants] session-20261218-101526.jsonl:305 decoded: {"type":"combatants","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"},"targets":["b8188d31e57ef9691914e9c8cee7b63c"],"creative":[]}
[combatants] session-20261218-101526.jsonl:320 raw: {"t": "2026-12-18T10:16:10.363", "dir": "S>C", "n": 149, "b64": "eyJ0eXBlIjoiY29tYmF0YW50cyIsInJlYWxtIjp7ImtpbmQiOiJob21lIiwib3duZXIiOiJiODE4OGQzMWU1N2VmOTY5MTkxNGU5YzhjZWU3YjYzYyJ9LCJ0YXJnZXRzIjpbImI4MTg4ZDMxZTU3ZWY5NjkxOTE0ZTljOGNlZTdiNjNjIl0sImNyZWF0aXZlIjpbXX0="}
[combatants] session-20261218-101526.jsonl:320 decoded: {"type":"combatants","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"},"targets":["b8188d31e57ef9691914e9c8cee7b63c"],"creative":[]}
[combatants] session-20261218-101526.jsonl:327 raw: {"t": "2026-12-18T10:16:12.962", "dir": "S>C", "n": 149, "b64": "eyJ0eXBlIjoiY29tYmF0YW50cyIsInJlYWxtIjp7ImtpbmQiOiJob21lIiwib3duZXIiOiJiODE4OGQzMWU1N2VmOTY5MTkxNGU5YzhjZWU3YjYzYyJ9LCJ0YXJnZXRzIjpbImI4MTg4ZDMxZTU3ZWY5NjkxOTE0ZTljOGNlZTdiNjNjIl0sImNyZWF0aXZlIjpbXX0="}
[combatants] session-20261218-101526.jsonl:327 decoded: {"type":"combatants","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"},"targets":["b8188d31e57ef9691914e9c8cee7b63c"],"creative":[]}
[combatants] session-20261218-101526.jsonl:333 raw: {"t": "2026-12-18T10:16:17.409", "dir": "S>C", "n": 149, "b64": "eyJ0eXBlIjoiY29tYmF0YW50cyIsInJlYWxtIjp7ImtpbmQiOiJob21lIiwib3duZXIiOiJiODE4OGQzMWU1N2VmOTY5MTkxNGU5YzhjZWU3YjYzYyJ9LCJ0YXJnZXRzIjpbImI4MTg4ZDMxZTU3ZWY5NjkxOTE0ZTljOGNlZTdiNjNjIl0sImNyZWF0aXZlIjpbXX0="}
[combatants] session-20261218-101526.jsonl:333 decoded: {"type":"combatants","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"},"targets":["b8188d31e57ef9691914e9c8cee7b63c"],"creative":[]}
[hit_refused] no examples
[player_slain] no examples
[player_hurt] session-20261213-025903.jsonl:60690 raw: {"t": "2026-12-13T03:24:46.271", "dir": "S>C", "n": 174, "b64": "eyJ0eXBlIjoicGxheWVyX2h1cnQiLCJyZWFsbSI6eyJraW5kIjoiZGltZW5zaW9uIiwia2V5IjoiYm9vay1iM2U2MmZmYWVkYzdiMDRhIn0sImJ5IjoiNzJlMjI4ZjYxODI0NDliM2IyYTk5MmEwYTExMDMxYjIiLCJoaXQiOnsiZGFtYWdlIjozLCJmcm9tIjpbNzE2LjcxODI2LDY1LjAsNzEyLjMwMTMzXX19"}
[player_hurt] session-20261213-025903.jsonl:60690 decoded: {"type":"player_hurt","realm":{"kind":"dimension","key":"book-b3e62ffaedc7b04a"},"by":"72e228f6182449b3b2a992a0a11031b2","hit":{"damage":3,"from":[716.71826,65.0,712.30133]}}
[player_hurt] session-20261213-102929.jsonl:19312 raw: {"t": "2026-12-13T10:49:28.490", "dir": "S>C", "n": 182, "b64": "eyJ0eXBlIjoicGxheWVyX2h1cnQiLCJyZWFsbSI6eyJraW5kIjoiaG9tZSIsIm93bmVyIjoiOGQyMWU3MmFmNTkyNjYwYzljNjczZDdjOTMwOWIwNTcifSwiYnkiOiI4ZDIxZTcyYWY1OTI2NjBjOWM2NzNkN2M5MzA5YjA1NyIsImhpdCI6eyJkYW1hZ2UiOjEsImZyb20iOlsxNzYuMjg4ODMsNjYuMCwzLjQ3MjQyNTddfX0="}
[player_hurt] session-20261213-102929.jsonl:19312 decoded: {"type":"player_hurt","realm":{"kind":"home","owner":"8d21e72af592660c9c673d7c9309b057"},"by":"8d21e72af592660c9c673d7c9309b057","hit":{"damage":1,"from":[176.28883,66.0,3.4724257]}}
[player_hurt] session-20261213-102929.jsonl:19321 raw: {"t": "2026-12-13T10:49:28.667", "dir": "S>C", "n": 181, "b64": "eyJ0eXBlIjoicGxheWVyX2h1cnQiLCJyZWFsbSI6eyJraW5kIjoiaG9tZSIsIm93bmVyIjoiOGQyMWU3MmFmNTkyNjYwYzljNjczZDdjOTMwOWIwNTcifSwiYnkiOiI4ZDIxZTcyYWY1OTI2NjBjOWM2NzNkN2M5MzA5YjA1NyIsImhpdCI6eyJkYW1hZ2UiOjEsImZyb20iOlsxNzYuMjg4NzcsNjYuMCwyLjg5NDI5OV19fQ=="}
[player_hurt] session-20261213-102929.jsonl:19321 decoded: {"type":"player_hurt","realm":{"kind":"home","owner":"8d21e72af592660c9c673d7c9309b057"},"by":"8d21e72af592660c9c673d7c9309b057","hit":{"damage":1,"from":[176.28877,66.0,2.894299]}}
[player_hurt] session-20261213-102929.jsonl:19338 raw: {"t": "2026-12-13T10:49:29.018", "dir": "S>C", "n": 181, "b64": "eyJ0eXBlIjoicGxheWVyX2h1cnQiLCJyZWFsbSI6eyJraW5kIjoiaG9tZSIsIm93bmVyIjoiOGQyMWU3MmFmNTkyNjYwYzljNjczZDdjOTMwOWIwNTcifSwiYnkiOiI4ZDIxZTcyYWY1OTI2NjBjOWM2NzNkN2M5MzA5YjA1NyIsImhpdCI6eyJkYW1hZ2UiOjEsImZyb20iOlsxNzYuMjkyODUsNjYuMCwyLjYxODY2OV19fQ=="}
[player_hurt] session-20261213-102929.jsonl:19338 decoded: {"type":"player_hurt","realm":{"kind":"home","owner":"8d21e72af592660c9c673d7c9309b057"},"by":"8d21e72af592660c9c673d7c9309b057","hit":{"damage":1,"from":[176.29285,66.0,2.618669]}}
=== 3. CONTEXT AROUND FIRST player_hit (25 before, 10 after; cut to 420 chars) ===
first player_hit: session-20261213-025903.jsonl:25437
   session-20261213-025903.jsonl:25412 [C>S] {"type":"mob_frame","frame":{"t":95216,"mobs":"tIiatAMEAPPktwWAQfq0BYeKgIARqQEABBD0AcgBAAAAAMQDAAAAAMgBAI4BAI4B","town":true}}
   session-20261213-025903.jsonl:25413 [C>S] {"type":"pose_motion","position":[716.514,65.0,706.2705],"yaw":3.3347762,"motion":34058516338966529}
   session-20261213-025903.jsonl:25414 [C>S] {"type":"mob_frame","frame":{"t":95316,"mobs":"tIiatAMEAPPStwWAQfq0BYeKgIARqwEAABD0AcgBAAAAANoDAAAAAMgBAI4BAI4B","town":true}}
   session-20261213-025903.jsonl:25415 [C>S] {"type":"living_mobs","realm":{"kind":"dimension","key":"book-b3e62ffaedc7b04a"},"lives":[{"id":36,"kind":0,"kit":0,"p":[692.70795,65.0,704.3321],"dungeon":false},{"id":6178423690,"kind":5,"kit":0,"p":[697.85443,65.0,685.67737],"dungeon":false},{"id":6934198846,"kind":5,"kit":0,"p":[689.95483,65.0,691.9963],"dungeon":false},{"id":6812607468,"kind":5,"kit":0,"p":[718.74524,65.0,692.9629],"dungeon":false},{"id":6502978...
   session-20261213-025903.jsonl:25416 [C>S] {"type":"pose_motion","position":[716.514,65.0,706.2705],"yaw":3.2793233,"motion":62206014010032129}
   session-20261213-025903.jsonl:25417 [S>C] {"type":"poses_moving","players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.8311,65.0,711.6907],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2711],"yaw":3.616896}],"motions":[6650479849660874794,18367931124387545089]}
   session-20261213-025903.jsonl:25418 [C>S] {"type":"mob_frame","frame":{"t":95416,"mobs":"tIiatAMEAPPAtwWAQfq0BYeKgIARqwEAABD0AcgBAAAAAPADAAAAAMgBAI4BAI4BvvS96gkNBL/6sQWAQYC0BQXQgIAQAAAAEMgByAEAAArHAQAAAAAAyAEAAADIAQ","town":true}}
   session-20261213-025903.jsonl:25419 [C>S] {"type":"shots","shots":[{"kind":"bolt","position":[716.3519,66.28475,706.9995],"velocity":[1.1670628,-1.121835,6.810247],"spell":1,"range":15.000024,"item":310}]}
   session-20261213-025903.jsonl:25420 [C>S] {"type":"pose_motion","position":[716.514,65.0,706.2705],"yaw":3.2825513,"motion":90634986657742849}
   session-20261213-025903.jsonl:25421 [S>C] {"type":"poses_moving","players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.80286,65.0,711.5802],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2711],"yaw":3.616896}],"motions":[6669901623053910058,18367931124387545089]}
   session-20261213-025903.jsonl:25422 [S>C] {"type":"poses_moving","players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.80286,65.0,711.5802],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2711],"yaw":3.616896}],"motions":[6669901623053910058,18367931124387545089]}
   session-20261213-025903.jsonl:25423 [S>C] {"type":"poses_moving","players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.86224,65.0,711.248],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2711],"yaw":3.616896}],"motions":[6698893545655107626,18367931124387545089]}
   session-20261213-025903.jsonl:25424 [C>S] {"type":"mob_frame","frame":{"t":95516,"full":true,"mobs":"ioeNggcNABXuuQWAQdatBTXagIAQAAAAEMgByAEAAArHAQAAAAAAyAEAAADIAbSImrQDBADzsLcFgEH6tAWHioCAEasBAAAQ9AHIAQAAAACGBAAAAADIAQCOAQCOAb70veoJDQS/+rEFgEGAtAUF0ICAEAAAABDIAcgBAAAKxwEAAAAAAMgBAAAAyAHsx8CwCQ0Av+DOBYBB/LQFlO6AgBAAAAAQyAHIAQAACscBAAAAAADIAQAAAMgB46bunAgNAL/AvQWAQcDKBchAgIAQAAAAEMgByAEAAArHAQAAAAAAyAEAAADIAaSAgIAQIAP/2rQFgEGqwAX7CYAIAAAADQAAAAAAAAAAAAAAAMgB"...
   session-20261213-025903.jsonl:25425 [C>S] {"type":"pose_motion","position":[716.514,65.0,706.2705],"yaw":3.277844,"motion":118782484328808449}
   session-20261213-025903.jsonl:25426 [C>S] {"type":"mob_frame","frame":{"t":95616,"mobs":"tIiatAMEAPOetwWAQfq0BYeKgIARqwEAABD0AcgBAAAAAJwEAAAAAMgBAI4BAI4BvvS96gkNCr/2sQWKQYC0BYNNgIAQ2wH2BEwQyAHIAQAACscBAAAAAADIAQAAAMgB","town":true}}
   session-20261213-025903.jsonl:25427 [C>S] {"type":"pose_motion","position":[716.514,65.0,706.2705],"yaw":3.2736437,"motion":146648507023163393}
   session-20261213-025903.jsonl:25428 [C>S] {"type":"mob_frame","frame":{"t":95716,"mobs":"tIiatAMEAPOOtwWAQfq0BYeKgIARqwEAABD0AcgBAAAAALIEAAAAAMgBAI4BAI4BvvS96gkNCr/gsQWoQYi0BYNNgIAQ2wEyTBDIAcgBAAAKxwEAAAAAAMgBAAAAyAE","town":true}}
   session-20261213-025903.jsonl:25429 [S>C] {"type":"poses_moving","players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.86224,65.0,711.248],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2711],"yaw":3.616896}],"motions":[6698893545655107626,18367931124387545089]}
   session-20261213-025903.jsonl:25430 [C>S] {"type":"pose_motion","position":[716.514,65.0,706.2705],"yaw":3.2735915,"motion":174796004694228993}
   session-20261213-025903.jsonl:25431 [C>S] {"type":"mob_frame","frame":{"t":95816,"mobs":"tIiatAMEAPP8tgWAQfq0BYeKgIARqwEAABD0AcgBAAAAAMgEAAAAAMgBAI4BAI4BvvS96gkNCr/KsQWKQZC0BYNNgIAQ2wGRBEwQyAHIAQAACscBAAAAAADIAQAAAMgB","town":true}}
   session-20261213-025903.jsonl:25432 [C>S] {"type":"mob_frame","frame":{"t":95866,"town":true,"noises":[{"n":"place_pot","p":[44130,4160,44297],"v":45,"f":97}]}}
   session-20261213-025903.jsonl:25433 [C>S] {"type":"pose_motion","position":[716.514,65.0,706.2705],"yaw":3.273591,"motion":203224977342005249}
   session-20261213-025903.jsonl:25434 [C>S] {"type":"mob_frame","frame":{"t":95916,"mobs":"tIiatAMEAPPstgWAQfq0BYeKgIARZwAAEPQByAEAAAAAyAEAAAAAyAFjZGRkvvS96gkNAL+6sQWAQZa0BYNNgIAQTwAcEMgByAEAAArHAQAAAAAAyAEAAADIAQ","town":true,"noises":[{"n":"slime_squish","p":[44471,4160,44349],"v":14,"f":75}]}}
   session-20261213-025903.jsonl:25435 [C>S] {"type":"pose_motion","position":[716.514,65.0,706.2705],"yaw":3.1218538,"motion":231372475013005313}
   session-20261213-025903.jsonl:25436 [C>S] {"type":"mob_frame","frame":{"t":96016,"mobs":"tIiatAMEAPPwtgWAQfq0BYeKgIARZAAAEPQByAEAAAAAygEAAAAAyAFjZGRkvvS96gkNAL+0sQWAQZi0BYNNgIAQFwAIEMgByAEAAArHAQAAAAAAyAEAAADIAQ","town":true}}
>> session-20261213-025903.jsonl:25437 [C>S] {"type":"player_hit","target":"699f02a3c72938719fdbb771cca92cc7","hit":{"damage":4,"from":[716.885,65.77278,710.10767],"ranged":true}}
   session-20261213-025903.jsonl:25438 [S>C] {"type":"poses_moving","players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.992,65.0,710.92395],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2711],"yaw":3.616896}],"motions":[6726478093372751914,18367931124387545089]}
   session-20261213-025903.jsonl:25439 [S>C] {"type":"poses_moving","players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.992,65.0,710.92395],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2711],"yaw":3.616896}],"motions":[6726478093372751914,18367931124387545089]}
   session-20261213-025903.jsonl:25440 [C>S] {"type":"pose_motion","position":[716.514,65.0,706.2705],"yaw":2.9934673,"motion":259238497707294721}
   session-20261213-025903.jsonl:25441 [C>S] {"type":"mob_frame","frame":{"t":96116,"mobs":"tIiatAMEAPP+tgWAQfq0BYeKgIARmgEAABD0AcgBAAAAANwBAAAAAMgBY2RkZA","town":true}}
   session-20261213-025903.jsonl:25442 [C>S] {"type":"get_shared_books"}
   session-20261213-025903.jsonl:25443 [S>C] {"type":"progress_rejected","reason":"invalid account checkpoint"}
   session-20261213-025903.jsonl:25444 [S>C] {"type":"poses_moving","players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[716.992,65.0,710.92395],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.27057],"yaw":3.5348258}],"motions":[6726478093372751914,18395797147082096641]}
   session-20261213-025903.jsonl:25445 [C>S] {"type":"mob_frame","frame":{"t":96166,"town":true,"noises":[{"n":"slime_squish","p":[44481,4224,44349],"v":8,"f":117}]}}
   session-20261213-025903.jsonl:25446 [S>C] {"type":"poses_moving","players":[{"id":"699f02a3c72938719fdbb771cca92cc7","position":[717.0481,65.0,710.7719],"yaw":0.24682188},{"id":"b1fa4218b9051db29b355a396563d9bd","position":[716.514,65.0,706.2705],"yaw":3.277844}],"motions":[6758566240717766698,118782484328808449]}
   session-20261213-025903.jsonl:25447 [C>S] {"type":"pose_motion","position":[716.514,65.0,706.2705],"yaw":2.9797306,"motion":287667470355070977}
=== 4. combatants ===
first combatants: session-20261218-101526.jsonl:305
12 lines BEFORE the first combatants line:
  session-20261218-101526.jsonl:293 [C>S] {"type":"get_player_head_look","owner":"d20a1ae79ceec2c60abe60965d5bbe44"}
  session-20261218-101526.jsonl:294 [S>C] {"type":"poses_moving","players":[{"id":"45302ec04590f7361fc155d8793609db","position":[62.27614,65.0,62.81881],"yaw":2.8512304}],"motions":[15783146452495564803]}
  session-20261218-101526.jsonl:295 [S>C] {"type":"dimension_entries","request":1,"dimensions":[{"key":"book-b3e62ff437ff0f77","title":"give me somewhere good to mine","seed":12963101303390539639,"terrain":33},{"key":"book-b3e62fc62132b85a","title":"400 fire bats","seed":12963101105439553626,"terrain":33},{"key":"book-b3e62fd095cf893a","title":"I NEED EXPLOSIONNNNNNNNNNN","seed":12963101150345660730,"terrain":33},{"key":"book-b3e62f2fb34d0e30","title":"pussy...
  session-20261218-101526.jsonl:296 [S>C] {"type":"dimension_entries","request":2,"dimensions":[{"key":"book-b3e62f7da7b0fbcc","title":"post malone isnt that great","seed":12963100794163362764,"terrain":33},{"key":"book-b3e62f727eeaad55","title":"yer birds fanny is an incursion","seed":12963100746234637653,"terrain":33,"custom":{"fog":"#cdbaf6","form":"isles","id":"violet-isles","kind":"sky","place":[{"height":[50,120],"island_top":"grass","layout":"scatter"...
  session-20261218-101526.jsonl:297 [S>C] {"type":"pong","nonce":5783257736997502980}
  session-20261218-101526.jsonl:298 [S>C] {"type":"pong","nonce":5783264329622290436}
  session-20261218-101526.jsonl:299 [S>C] {"type":"player_head_look","owner":"b8188d31e57ef9691914e9c8cee7b63c","look":305800570}
  session-20261218-101526.jsonl:300 [S>C] {"type":"joined","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"},"seed":13523393018897280000,"terrain":33,"revision":166,"editable":true}
  session-20261218-101526.jsonl:301 [S>C] {"type":"operator","op":true}
  session-20261218-101526.jsonl:302 [S>C] {"type":"roster","players":[{"id":"b8188d31e57ef9691914e9c8cee7b63c","name":"femboi","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"}},{"id":"18d8671fcea3645ad254f4b80460347f","name":"laz","realm":{"kind":"dimension","key":"book-b3e62f53e369ff20"}},{"id":"d20a1ae79ceec2c60abe60965d5bbe44","name":"Nyan","realm":{"kind":"home","owner":"d20a1ae79ceec2c60abe60965d5bbe44"}},{"id":"ab28252817bf379b2666f23...
  session-20261218-101526.jsonl:303 [S>C] {"type":"mob_roles","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"},"authority":"b8188d31e57ef9691914e9c8cee7b63c","peers":["b8188d31e57ef9691914e9c8cee7b63c"]}
  session-20261218-101526.jsonl:304 [S>C] {"type":"dungeon","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"},"by":"","msg":{"d":"shared","on":true}}
up to 3 combatants example lines (decoded, cut to 1500 chars):
session-20261218-101526.jsonl:305 decoded: {"type":"combatants","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"},"targets":["b8188d31e57ef9691914e9c8cee7b63c"],"creative":[]}
session-20261218-101526.jsonl:320 decoded: {"type":"combatants","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"},"targets":["b8188d31e57ef9691914e9c8cee7b63c"],"creative":[]}
session-20261218-101526.jsonl:327 decoded: {"type":"combatants","realm":{"kind":"home","owner":"b8188d31e57ef9691914e9c8cee7b63c"},"targets":["b8188d31e57ef9691914e9c8cee7b63c"],"creative":[]}
=== 5. LINE WITH BOTH "kind":"hall" AND player_hit ===
NONE: no capture line contains both "kind":"hall" and player_hit.
TOTAL_OUTPUT_LINES=197
```

## Report

YES — the captures contain real `player_hit` frames from the client (C>S). There are 12 `player_hit` lines in total across 5 files, and every one of them has `"dir": "C>S"`: `session-20261213-025903.jsonl:25437`, `session-20261213-102929.jsonl:23127`, `session-20261213-104500.jsonl:7436`, `:7445`, `:7465`, `:11350`, `session-20261216-022951.jsonl:20602`, and `session-20261216-100132.jsonl:152557`, `:154039`, `:154561`, `:157297`, `:160258`. All 155 `player_hurt` lines are `"dir": "S>C"` (the server's reply to a hit). The first `player_hit` in any capture (sorted file order) is `session-20261213-025903.jsonl:25437` at `2026-12-13T03:14:42.458`, `"dir": "C>S"`, decoded `{"type":"player_hit","target":"699f02a3c72938719fdbb771cca92cc7","hit":{"damage":4,"from":[716.885,65.77278,710.10767],"ranged":true}}`; in the 25 frames before it (lines 25412–25436) the only server-to-client (S>C) frame type is `poses_moving` (5 frames: lines 25417, 25421, 25422, 25423, 25429); the other 20 frames are C>S (`mob_frame`, `pose_motion`, `living_mobs`, `shots`). The server's matching `player_hurt` for the second-player `player_hit` at `session-20261213-102929.jsonl:23127` (target `8d21e72af592660c9c673d7c9309b057`, damage 4, `from` `[175.68237,67.49211,-3.5097036]`, ranged true) appears 0.209 s later in the other client's capture as `session-20261213-104500.jsonl:10835` S>C `{"type":"player_hurt","realm":{"kind":"home","owner":"8d21e72af592660c9c673d7c9309b057"},"by":"b1fa4218b9051db29b355a396563d9bd","hit":{"damage":4,"from":[175.68237,67.49211,-3.5097036],"ranged":true}}`. No capture contains `hit_refused` or `player_slain`; `combatants` appears only as S>C in `session-20261218-101526.jsonl` (57), `session-20261218-105453.jsonl` (40) and `session-20261220-105744.jsonl` (93), with realm kinds `home` / `dimension`; no line contains both `"kind":"hall"` and `player_hit`. Raw capture lines never contain the searched substrings directly (`raw_substring_line_hits=0`) because every payload is base64 in `"b64"`; `decoded_substring_line_hits=947` is the script's total of per-substring line matches across all files.
