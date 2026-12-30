# Hall-kind (`client+0xb510 == 1`) compares in Pebble 2301 (2026-12-30)

## Executive summary

The client compares the realm kind at `client+0xb510` against `1` at **24 sites** in 23 functions: **3 KNOWN** (the already-hooked sites: compare `0x14010ab29`, load `0x14010c07d` + compare `0x14010c084`, lea `0x14036b070` + compare `0x14036b07f` 16 bytes from known `0x14036b060`) and **21 NEW**. The script `C:\Users\User\AppData\Local\Temp\opencode\user-launch\hall_kind_sites.py` ran `_re.field_funcs` as a module (`0xb510`: 462 uses in 224 functions), decoded every use line and confirmed every candidate with `_re.disx_window.py`. A raw `.text` scan for direct `cmp [reg+0xb510], 1` encodings found 0 sites beyond the `field_funcs` list; there is no `[r12/rsp+0xb510]` SIB form; no load-then-compare site beyond the 12-byte window and no lea-then-compare site beyond the 48-byte window (checked with a separate wide-prefilter pass).

Files written in `C:\Users\User\AppData\Local\Temp\opencode\user-launch\`:
- `hall_kind_sites.py` (the script)
- `field_b510.txt` (raw `field_funcs` output, 687 lines)
- `hall_kind_sites_full.txt` (complete uncapped report, 536 lines)
- `hall_kind_sites_stdout.txt` (the 260-line-capped stdout)
- `hall_kind_sites_stderr.txt` (progress/site list)

Commands run:
```
Set-Location 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble'
$py = 'C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe'
$exe = 'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe'
$o = & $py -m _re.field_funcs $exe 0xb510 --uses 40 2>&1 | ForEach-Object { [string]$_ }
$o | Set-Content (Join-Path $env:LOCALAPPDATA 'Temp\opencode\user-launch\field_b510.txt')
& $py "$env:LOCALAPPDATA\Temp\opencode\user-launch\hall_kind_sites.py" > "$env:LOCALAPPDATA\Temp\opencode\user-launch\hall_kind_sites_stdout.txt" 2> "$env:LOCALAPPDATA\Temp\opencode\user-launch\hall_kind_sites_stderr.txt"
```
The script calls `fnlabel.py` with `_re\rust_source_map_2301.json` for the enclosing functions of the NEW sites.

## Complete script output (uncapped)

```
SUMMARY: 24 sites (3 KNOWN, 21 NEW)
raw-scan extras not in field_funcs output: 0

SUMMARY TABLE (anchor = first instruction of the sequence; flag is KNOWN when anchor OR compare is within 16 bytes of a known address)
01. 0x1400f9856 NEW    via=load   fn=0x1400f90e0 | anchor: mov rax, qword ptr [r13 + 0xb510] | cmp@0x1400f9863: cmp eax, 1 | jcc@0x1400f9866: je 0x1400f98d8
02. 0x14010ab07 KNOWN  via=lea    fn=0x14010aab0 | anchor: lea rsi, [rdx + 0xb510] | cmp@0x14010ab29: cmp dword ptr [rsi], 1 | jcc@0x14010ab2c: je 0x14010ab3b [nearest known 0x14010ab29, dist 0 via compare]
03. 0x14010b7d1 NEW    via=lea    fn=0x14010b710 | anchor: lea rdi, [rcx + 0xb510] | cmp@0x14010b7f0: cmp dword ptr [rdi], 1 | jcc@0x14010b7f3: jne 0x14010b846
04. 0x14010c07d KNOWN  via=load   fn=0x14010bd30 | anchor: mov rax, qword ptr [r9 + 0xb510] | cmp@0x14010c084: cmp eax, 1 | jcc@0x14010c087: je 0x14010d19f [nearest known 0x14010c07d, dist 0 via anchor]
05. 0x140171936 NEW    via=load   fn=0x1401718b0 | anchor: mov rax, qword ptr [rsi + 0xb510] | cmp@0x140171943: cmp eax, 1 | jcc@0x140171946: jne 0x140171a22
06. 0x1401a358f NEW    via=load   fn=0x1401a2af0 | anchor: mov rsi, qword ptr [r14 + 0xb510] | cmp@0x1401a359c: cmp esi, 1 | jcc@0x1401a359f: je 0x1401a35b5
07. 0x1401a793a NEW    via=direct fn=0x1401a7930 | anchor: cmp dword ptr [rcx + 0xb510], 1 | cmp@0x1401a793a: cmp dword ptr [rcx + 0xb510], 1 | jcc@0x1401a7941: jne 0x1401a7abb
08. 0x1401cb7fe NEW    via=load   fn=0x1401cab20 | anchor: mov r13, qword ptr [rsi + 0xb510] | cmp@0x1401cb805: cmp r13, 1 | jcc: (none within 16 bytes)
09. 0x140226a4f NEW    via=load   fn=0x140225c00 | anchor: mov rax, qword ptr [rdi + 0xb510] | cmp@0x140226a56: cmp rax, 1 | jcc@0x140226a5a: je 0x140226dea
10. 0x140247f50 NEW    via=load   fn=0x140247da0 | anchor: mov r15, qword ptr [rbx + 0xb510] | cmp@0x140247f57: cmp r15, 1 | jcc@0x140247f5b: je 0x140247f6e
11. 0x14024a923 NEW    via=load   fn=0x140249af0 | anchor: mov rsi, qword ptr [r15 + 0xb510] | cmp@0x14024a92a: cmp rsi, 1 | jcc@0x14024a92e: je 0x14024a944
12. 0x14026aae2 NEW    via=load   fn=0x14026a1a0 | anchor: mov rax, qword ptr [rax + 0xb510] | cmp@0x14026aaef: cmp eax, 1 | jcc@0x14026aaf2: je 0x14026ab38
13. 0x14030056d NEW    via=direct fn=0x1403001c0 | anchor: cmp qword ptr [rsi + 0xb510], 1 | cmp@0x14030056d: cmp qword ptr [rsi + 0xb510], 1 | jcc: (none within 16 bytes)
14. 0x1403112e9 NEW    via=direct fn=0x14030f390 | anchor: cmp dword ptr [rdi + 0xb510], 1 | cmp@0x1403112e9: cmp dword ptr [rdi + 0xb510], 1 | jcc@0x1403112f0: jne 0x1403113ae
15. 0x14031a7b5 NEW    via=load   fn=0x140319d80 | anchor: mov r14, qword ptr [rdi + 0xb510] | cmp@0x14031a7c2: cmp r14d, 1 | jcc@0x14031a7c6: je 0x14031a7dc
16. 0x14033e930 NEW    via=load   fn=0x14032fcf0 | anchor: mov rax, qword ptr [rax + 0xb510] | cmp@0x14033e93d: cmp eax, 1 | jcc@0x14033e940: jne 0x14033e96f
17. 0x14036b070 KNOWN  via=lea    fn=0x14032fcf0 | anchor: lea rsi, [rcx + 0xb510] | cmp@0x14036b07f: cmp qword ptr [rsi], 1 | jcc@0x14036b088: jne 0x14036d0a5 [nearest known 0x14036b060, dist 16 via anchor]
18. 0x14037c967 NEW    via=direct fn=0x14037c6f0 | anchor: cmp dword ptr [rsi + 0xb510], 1 | cmp@0x14037c967: cmp dword ptr [rsi + 0xb510], 1 | jcc@0x14037c96e: je 0x14037ca61
19. 0x1403824a4 NEW    via=load   fn=0x14037d1a0 | anchor: mov rax, qword ptr [rdx + 0xb510] | cmp@0x1403824ab: cmp eax, 1 | jcc@0x1403824ae: jne 0x1403824f6
20. 0x1403b544c NEW    via=lea    fn=0x1403b3710 | anchor: lea rax, [rsi + 0xb510] | cmp@0x1403b5453: cmp dword ptr [rax], 1 | jcc@0x1403b5456: jne 0x1403b5466
21. 0x140401014 NEW    via=direct fn=0x1403ff380 | anchor: cmp dword ptr [rbx + 0xb510], 1 | cmp@0x140401014: cmp dword ptr [rbx + 0xb510], 1 | jcc@0x14040101b: je 0x140401035
22. 0x1404769c7 NEW    via=load   fn=0x1404769c0 | anchor: mov rsi, qword ptr [rcx + 0xb510] | cmp@0x1404769d4: cmp esi, 1 | jcc@0x1404769d7: je 0x1404769fc
23. 0x14047d54b NEW    via=load   fn=0x14047d410 | anchor: mov rax, qword ptr [rcx + 0xb510] | cmp@0x14047d55a: cmp eax, 1 | jcc@0x14047d55d: je 0x14047d5a1
24. 0x1404cf608 NEW    via=load   fn=0x1404cbf90 | anchor: mov rax, qword ptr [rsi + 0xb510] | cmp@0x1404cf615: cmp eax, 1 | jcc@0x1404cf618: je 0x1404cf632

LABELS for NEW-site enclosing functions (fnlabel.py, _re/rust_source_map_2301.json):
  0x1400f90e0..0x1400fba2b (size 0x294b)  index.crates.io-1949cf8c6b5b557f/glam-0.34.3/src/i32/ivec2.rs:439; wandgame.rs:135/201; wands.rs:154/165; world.rs:353/371/404
  0x14010b710..0x14010bd29 (size 0x619)  (unlabelled)
  0x1401718b0..0x140171b45 (size 0x295)  (unlabelled)
  0x1401a2af0..0x1401a4baf (size 0x20bf)  multiplayer/test_realm.rs:148; thread/local.rs:429
  0x1401a7930..0x1401a7b7b (size 0x24b)  (unlabelled)
  0x1401cab20..0x1401ccaf3 (size 0x1fd3)  collections/btree/navigate.rs:552; multiplayer/online_vehicles.rs:206; multiplayer/portal_preview.rs:372
  0x140225c00..0x140227485 (size 0x1885)  inventory.rs:871; portalwand/pencil.rs:962/968/969; thread/local.rs:429
  0x140247da0..0x140248003 (size 0x263)  (unlabelled)
  0x140249af0..0x14024dd86 (size 0x4296)  inventory.rs:871; multiplayer/ground_items.rs:1093; multiplayer/online_signs.rs:231; multiplayer/progress.rs:1045
  0x14026a1a0..0x14026bf7c (size 0x1ddc)  dungeon/victory.rs:186/208/240/256/272/273
  0x1403001c0..0x140305fc0 (size 0x5e00)  (unlabelled)
  0x14030f390..0x140311b56 (size 0x27c6)  thread/local.rs:429; world.rs:371
  0x140319d80..0x14031b381 (size 0x1601)  world.rs:371
  0x14032fcf0..0x140370528 (size 0x40838)  balloons.rs:292/300/432/464/465; blocks.rs:1638/1657; bound.rs:497/512/565/568/571; cart.rs:993/1040/1042; game.rs:4308/4646/5212/5219/5237; gear_game.rs:526/532; gear_roll.rs:703; greeter.rs:723/807/819/838/843/850; infopanel.rs:288; inventory.rs:871; jellygut.rs:43/59/61; mineshaft.rs:117; multiplayer/ground_items.rs:1472/1513/1539/1559/1560/1566; multiplayer/pvp.rs:299; num/f64.rs:1643; portalcombat.rs:285/297/298; portalgame.rs:1323/1327/1684/1728/1731; portalwand.rs:952; propgame.rs:1460/1469/1475/1479; snowfolk.rs:740/745; spores.rs:141; sync/once.rs:227; thread/local.rs:429/487; train.rs:127/128/172; wandaim.rs:198; world.rs:353/371/387/391/404/413; world/streamed.rs:45/57/74
  0x14037c6f0..0x14037cf52 (size 0x862)  (unlabelled)
  0x14037d1a0..0x14038d230 (size 0x10090)  collections/btree/navigate.rs:164/552; dungeon/view.rs:141/143/182; game.rs:5841/5845/5883/6065/6095/6101; inventory.rs:871; num/f32.rs:1665; portalwand/pencil.rs:1065; propgame.rs:266/307/321; vec/mod.rs:2990; world.rs:371
  0x1403b3710..0x1403b662e (size 0x2f1e)  collections/btree/navigate.rs:164/552; multiplayer/quick_cross.rs:155/324; multiplayer/realms.rs:1255/1459
  0x1403ff380..0x140402645 (size 0x32c5)  (unlabelled)
  0x1404769c0..0x140476a3f (size 0x7f)  (unlabelled)
  0x14047d410..0x14047d634 (size 0x224)  (unlabelled)
  0x1404cbf90..0x1404d03ce (size 0x443e)  dungeon/play.rs:669; dungeon/record.rs:100; multiplayer/quick_cross.rs:393; thread/local.rs:429; world.rs:371

INPUT/ATTACK PATH classification (by enclosing function start):
  0x1400f90e0 anchor=0x1400f9856 cmp=0x1400f9863 -> other | 0x1400f90e0..0x1400fba2b (size 0x294b)  index.crates.io-1949cf8c6b5b557f/glam-0.34.3/src/i32/ivec2.rs:439; wandgame.rs:135/201; wands.rs:154/165; world.rs:353/371/404
  0x14010b710 anchor=0x14010b7d1 cmp=0x14010b7f0 -> other | 0x14010b710..0x14010bd29 (size 0x619)  (unlabelled)
  0x1401718b0 anchor=0x140171936 cmp=0x140171943 -> other | 0x1401718b0..0x140171b45 (size 0x295)  (unlabelled)
  0x1401a2af0 anchor=0x1401a358f cmp=0x1401a359c -> other | 0x1401a2af0..0x1401a4baf (size 0x20bf)  multiplayer/test_realm.rs:148; thread/local.rs:429
  0x1401a7930 anchor=0x1401a793a cmp=0x1401a793a -> other | 0x1401a7930..0x1401a7b7b (size 0x24b)  (unlabelled)
  0x1401cab20 anchor=0x1401cb7fe cmp=0x1401cb805 -> other | 0x1401cab20..0x1401ccaf3 (size 0x1fd3)  collections/btree/navigate.rs:552; multiplayer/online_vehicles.rs:206; multiplayer/portal_preview.rs:372
  0x140225c00 anchor=0x140226a4f cmp=0x140226a56 -> other | 0x140225c00..0x140227485 (size 0x1885)  inventory.rs:871; portalwand/pencil.rs:962/968/969; thread/local.rs:429
  0x140247da0 anchor=0x140247f50 cmp=0x140247f57 -> other | 0x140247da0..0x140248003 (size 0x263)  (unlabelled)
  0x140249af0 anchor=0x14024a923 cmp=0x14024a92a -> other | 0x140249af0..0x14024dd86 (size 0x4296)  inventory.rs:871; multiplayer/ground_items.rs:1093; multiplayer/online_signs.rs:231; multiplayer/progress.rs:1045
  0x14026a1a0 anchor=0x14026aae2 cmp=0x14026aaef -> other | 0x14026a1a0..0x14026bf7c (size 0x1ddc)  dungeon/victory.rs:186/208/240/256/272/273
  0x1403001c0 anchor=0x14030056d cmp=0x14030056d -> other | 0x1403001c0..0x140305fc0 (size 0x5e00)  (unlabelled)
  0x14030f390 anchor=0x1403112e9 cmp=0x1403112e9 -> other | 0x14030f390..0x140311b56 (size 0x27c6)  thread/local.rs:429; world.rs:371
  0x140319d80 anchor=0x14031a7b5 cmp=0x14031a7c2 -> other | 0x140319d80..0x14031b381 (size 0x1601)  world.rs:371
  0x14032fcf0 anchor=0x14033e930 cmp=0x14033e93d -> per-frame world update | 0x14032fcf0..0x140370528 (size 0x40838)  balloons.rs:292/300/432/464/465; blocks.rs:1638/1657; bound.rs:497/512/565/568/571; cart.rs:993/1040/1042; game.rs:4308/4646/5212/5219/5237; gear_game.rs:526/532; gear_roll.rs:703; greeter.rs:723/807/819/838/843/850; infopanel.rs:288; inventory.rs:871; jellygut.rs:43/59/61; mineshaft.rs:117; multiplayer/ground_items.rs:1472/1513/1539/1559/1560/1566; multiplayer/pvp.rs:299; num/f64.rs:1643; portalcombat.rs:285/297/298; portalgame.rs:1323/1327/1684/1728/1731; portalwand.rs:952; propgame.rs:1460/1469/1475/1479; snowfolk.rs:740/745; spores.rs:141; sync/once.rs:227; thread/local.rs:429/487; train.rs:127/128/172; wandaim.rs:198; world.rs:353/371/387/391/404/413; world/streamed.rs:45/57/74
  0x14037c6f0 anchor=0x14037c967 cmp=0x14037c967 -> other | 0x14037c6f0..0x14037cf52 (size 0x862)  (unlabelled)
  0x14037d1a0 anchor=0x1403824a4 cmp=0x1403824ab -> item use update | 0x14037d1a0..0x14038d230 (size 0x10090)  collections/btree/navigate.rs:164/552; dungeon/view.rs:141/143/182; game.rs:5841/5845/5883/6065/6095/6101; inventory.rs:871; num/f32.rs:1665; portalwand/pencil.rs:1065; propgame.rs:266/307/321; vec/mod.rs:2990; world.rs:371
  0x1403b3710 anchor=0x1403b544c cmp=0x1403b5453 -> other | 0x1403b3710..0x1403b662e (size 0x2f1e)  collections/btree/navigate.rs:164/552; multiplayer/quick_cross.rs:155/324; multiplayer/realms.rs:1255/1459
  0x1403ff380 anchor=0x140401014 cmp=0x140401014 -> other | 0x1403ff380..0x140402645 (size 0x32c5)  (unlabelled)
  0x1404769c0 anchor=0x1404769c7 cmp=0x1404769d4 -> other | 0x1404769c0..0x140476a3f (size 0x7f)  (unlabelled)
  0x14047d410 anchor=0x14047d54b cmp=0x14047d55a -> other | 0x14047d410..0x14047d634 (size 0x224)  (unlabelled)
  0x1404cbf90 anchor=0x1404cf608 cmp=0x1404cf615 -> other | 0x1404cbf90..0x1404d03ce (size 0x443e)  dungeon/play.rs:669; dungeon/record.rs:100; multiplayer/quick_cross.rs:393; thread/local.rs:429; world.rs:371

CONTEXT BLOCKS (96 bytes from 32 bytes before each NEW compare):
--- CONTEXT NEW anchor=0x1400f9856 cmp=0x1400f9863 fn=0x1400f90e0 path=other --- 99 bytes from 0x1400f9840 (compare-32=0x1400f9843; boundary aligned)
1400f9840  jne      0x1400f98d8
1400f9846  mov      rax, qword ptr [r13 + 0xb748]
1400f984d  cmp      eax, -1
1400f9850  jne      0x1400f98d8
1400f9856  mov      rax, qword ptr [r13 + 0xb510]
1400f985d  cmp      rax, -1
1400f9861  je       0x1400f98d8
1400f9863  cmp      eax, 1
1400f9866  je       0x1400f98d8
1400f9868  lea      rcx, [r13 + 0xb510]
1400f986f  call     0x1416312c0
1400f9874  test     al, al
1400f9876  jne      0x1400f98d8
1400f9878  lea      rdi, [r13 + 0x53d0]
1400f987f  mov      rcx, rdi
1400f9882  call     0x14079e130
1400f9887  test     al, al
1400f9889  je       0x1400f98d8
1400f988b  mov      rax, qword ptr [rsp + 0x50]
1400f9890  movss    xmm0, dword ptr [rax + 8]
1400f9895  minss    xmm6, dword ptr [rip + 0x25cde4f]
1400f989d  movsd    xmm1, qword ptr [rax]

--- CONTEXT NEW anchor=0x14010b7d1 cmp=0x14010b7f0 fn=0x14010b710 path=other --- 97 bytes from 0x14010b7cf (compare-32=0x14010b7d0; boundary aligned)
14010b7cf  je       0x14010b7f5
14010b7d1  lea      rdi, [rcx + 0xb510]
14010b7d8  mov      rsi, rcx
14010b7db  mov      rcx, rdi
14010b7de  mov      r13, rdx
14010b7e1  movaps   xmm6, xmm3
14010b7e4  mov      rbx, r8
14010b7e7  call     0x1416312c0
14010b7ec  test     al, al
14010b7ee  jne      0x14010b7f5
14010b7f0  cmp      dword ptr [rdi], 1
14010b7f3  jne      0x14010b846
14010b7f5  movaps   xmm6, xmmword ptr [rsp + 0x1e0]
14010b7fd  movaps   xmm7, xmmword ptr [rsp + 0x1f0]
14010b805  movaps   xmm8, xmmword ptr [rsp + 0x200]
14010b80e  movaps   xmm9, xmmword ptr [rsp + 0x210]
14010b817  movaps   xmm10, xmmword ptr [rsp + 0x220]
14010b820  movaps   xmm11, xmmword ptr [rsp + 0x230]

--- CONTEXT NEW anchor=0x140171936 cmp=0x140171943 fn=0x1401718b0 path=other --- 101 bytes from 0x14017191e (compare-32=0x140171923; boundary aligned)
14017191e  mov      rax, qword ptr [rsi + 0xb728]
140171925  cmp      eax, -1
140171928  jne      0x14017194c
14017192a  mov      rax, qword ptr [rsi + 0xb748]
140171931  cmp      eax, -1
140171934  jne      0x14017194c
140171936  mov      rax, qword ptr [rsi + 0xb510]
14017193d  cmp      rax, -1
140171941  je       0x14017194c
140171943  cmp      eax, 1
140171946  jne      0x140171a22
14017194c  mov      byte ptr [rsp + 0x20], bl
140171950  mov      rcx, rsi
140171953  mov      rdx, rdi
140171956  movaps   xmm2, xmm6
140171959  movaps   xmm3, xmm7
14017195c  call     0x140171b50
140171961  lea      rcx, [rsi + 0x18910]
140171968  lea      rbx, [rsi + 0x3a80]
14017196f  movss    dword ptr [rsp + 0x20], xmm7
140171975  mov      byte ptr [rsp + 0x28], 0
14017197a  mov      rdx, rbx
14017197d  mov      r8, rdi
140171980  movaps   xmm3, xmm6

--- CONTEXT NEW anchor=0x1401a358f cmp=0x1401a359c fn=0x1401a2af0 path=other --- 100 bytes from 0x1401a3578 (compare-32=0x1401a357c; boundary aligned)
1401a3578  mov      rax, qword ptr [rsp + 0x1e760]
1401a3580  mov      qword ptr [rsi + 0x10], rax
1401a3584  movaps   xmm0, xmmword ptr [rsp + 0x1e750]
1401a358c  movaps   xmmword ptr [rsi], xmm0
1401a358f  mov      rsi, qword ptr [r14 + 0xb510]
1401a3596  cmp      rsi, -1
1401a359a  je       0x1401a3607
1401a359c  cmp      esi, 1
1401a359f  je       0x1401a35b5
1401a35a1  lea      rdx, [r14 + 0xb518]
1401a35a8  lea      rcx, [rsp + 0x108]
1401a35b0  call     0x142604450
1401a35b5  mov      qword ptr [rsp + 0x100], rsi
1401a35bd  lea      rcx, [rsp + 0x1e750]
1401a35c5  lea      rdx, [rsp + 0x100]
1401a35cd  xor      r8d, r8d
1401a35d0  mov      r9b, 1
1401a35d3  call     0x141778130

--- CONTEXT NEW anchor=0x1401a793a cmp=0x1401a793a fn=0x1401a7930 path=other --- 96 bytes from 0x1401a7930 (compare-32=0x1401a791a; boundary aligned)
1401a7930  push     r14
1401a7932  push     rsi
1401a7933  push     rdi
1401a7934  push     rbp
1401a7935  push     rbx
1401a7936  sub      rsp, 0x30
1401a793a  cmp      dword ptr [rcx + 0xb510], 1
1401a7941  jne      0x1401a7abb
1401a7947  mov      rax, qword ptr [rcx + 0x1950]
1401a794e  mov      r9, qword ptr [rcx + 0x1580]
1401a7955  cmp      rax, r9
1401a7958  jae      0x1401a7b67
1401a795e  mov      r8, qword ptr [rcx + 0x1578]
1401a7965  shl      rax, 5
1401a7969  cmp      word ptr [r8 + rax + 0x16], 0
1401a7970  setne    r9b
1401a7974  cmp      word ptr [r8 + rax + 0x14], 0
1401a797b  setne    r8b
1401a797f  xor      eax, eax
1401a7981  test     r9b, r8b
1401a7984  jne      0x1401a7abd

--- CONTEXT NEW anchor=0x1401cb7fe cmp=0x1401cb805 fn=0x1401cab20 path=other --- 103 bytes from 0x1401cb7de (compare-32=0x1401cb7e5; boundary aligned)
1401cb7de  addss    xmm6, dword ptr [rip + 0x25003f2]
1401cb7e6  movss    dword ptr [rsi + 0x7238], xmm6
1401cb7ee  lea      rdi, [rsp + 0x58]
1401cb7f3  mov      rcx, rdi
1401cb7f6  mov      rdx, rsi
1401cb7f9  call     0x1401ca330
1401cb7fe  mov      r13, qword ptr [rsi + 0xb510]
1401cb805  cmp      r13, 1
1401cb809  sete     byte ptr [rsp + 0x3f]
1401cb80e  mov      qword ptr [rsp + 0x30], rsi
1401cb813  lea      rcx, [rsi + 0x7200]
1401cb81a  mov      qword ptr [rsp + 0x150], rdi
1401cb822  mov      al, 1
1401cb824  mov      dword ptr [rsp + 0x40], eax
1401cb828  lea      rdx, [rsp + 0x150]
1401cb830  call     0x1417f7f50
1401cb835  xor      eax, eax
1401cb837  cmp      r13d, 1
1401cb83b  sete     al

--- CONTEXT NEW anchor=0x140226a4f cmp=0x140226a56 fn=0x140225c00 path=other --- 98 bytes from 0x140226a34 (compare-32=0x140226a36; boundary aligned)
140226a34  mov      dword ptr [rsp + 0x70], eax
140226a38  mov      rax, qword ptr [rsp + 0x48]
140226a3d  mov      qword ptr [rsp + 0x68], rax
140226a42  cmp      dword ptr [rdi + 0xfea8], -2
140226a49  jne      0x140226dea
140226a4f  mov      rax, qword ptr [rdi + 0xb510]
140226a56  cmp      rax, 1
140226a5a  je       0x140226dea
140226a60  cmp      byte ptr [rdi + 0x108e0], 0
140226a67  jne      0x140226dea
140226a6d  mov      rcx, qword ptr [rdi + 0xb768]
140226a74  cmp      ecx, -1
140226a77  jne      0x140226dea
140226a7d  mov      rcx, qword ptr [rdi + 0xb728]
140226a84  cmp      ecx, -1
140226a87  jne      0x140226dea
140226a8d  mov      rcx, qword ptr [rdi + 0xb748]

--- CONTEXT NEW anchor=0x140247f50 cmp=0x140247f57 fn=0x140247da0 path=other --- 101 bytes from 0x140247f32 (compare-32=0x140247f37; boundary aligned)
140247f32  add      rcx, 0xaf20
140247f39  lea      rdx, [rsp + 0x20]
140247f3e  call     0x140702940
140247f43  test     rax, rax
140247f46  je       0x140247f4d
140247f48  mov      r14, qword ptr [rax]
140247f4b  jmp      0x140247f50
140247f4d  xor      r14d, r14d
140247f50  mov      r15, qword ptr [rbx + 0xb510]
140247f57  cmp      r15, 1
140247f5b  je       0x140247f6e
140247f5d  lea      rdx, [rbx + 0xb518]
140247f64  lea      rcx, [rsp + 0x30]
140247f69  call     0x142604450
140247f6e  mov      qword ptr [rsp + 0x50], r15
140247f73  movdqu   xmm0, xmmword ptr [rsp + 0x30]
140247f79  movdqu   xmmword ptr [rsp + 0x58], xmm0
140247f7f  mov      rax, qword ptr [rsp + 0x40]
140247f84  mov      qword ptr [rsp + 0x68], rax
140247f89  mov      rax, qword ptr [rsp + 0x20]
140247f8e  mov      qword ptr [rsp + 0x78], rax
140247f93  mov      eax, dword ptr [rsp + 0x28]

--- CONTEXT NEW anchor=0x14024a923 cmp=0x14024a92a fn=0x140249af0 path=other --- 98 bytes from 0x14024a908 (compare-32=0x14024a90a; boundary aligned)
14024a908  mov      qword ptr [rsp + 0x1f8], 0x15
14024a914  mov      qword ptr [rsp + 0x200], rax
14024a91c  mov      dword ptr [rsp + 0x208], edx
14024a923  mov      rsi, qword ptr [r15 + 0xb510]
14024a92a  cmp      rsi, 1
14024a92e  je       0x14024a944
14024a930  lea      rdx, [r15 + 0xb518]
14024a937  lea      rcx, [rsp + 0xb0]
14024a93f  call     0x142604450
14024a944  mov      qword ptr [rsp + 0xa8], rsi
14024a94c  lea      rax, [r15 + 0x19ef4]
14024a953  lea      rcx, [r15 + 0x19f18]
14024a95a  lea      rdx, [r15 + 0x19f1c]
14024a961  cmp      byte ptr [r15 + 0x19fb0], 0

--- CONTEXT NEW anchor=0x14026aae2 cmp=0x14026aaef fn=0x14026a1a0 path=other --- 103 bytes from 0x14026aac8 (compare-32=0x14026aacf; boundary aligned)
14026aac8  movss    dword ptr [rsp + 0xbc], xmm0
14026aad1  mov      r13b, 1
14026aad4  mov      rax, qword ptr [rsp + 0x30]
14026aad9  cmp      byte ptr [rax + 0x5aba], 0
14026aae0  je       0x14026ab38
14026aae2  mov      rax, qword ptr [rax + 0xb510]
14026aae9  cmp      rax, -1
14026aaed  je       0x14026ab38
14026aaef  cmp      eax, 1
14026aaf2  je       0x14026ab38
14026aaf4  cmp      eax, 2
14026aaf7  jne      0x14026b6a9
14026aafd  mov      rax, qword ptr [rsp + 0x30]
14026ab02  cmp      qword ptr [rax + 0xb528], 0xf
14026ab0a  jb       0x14026b6a9
14026ab10  mov      rax, qword ptr [rsp + 0x30]
14026ab15  mov      rax, qword ptr [rax + 0xb520]
14026ab1c  mov      rcx, qword ptr [rip + 0x2bf421d]
14026ab23  xor      rcx, qword ptr [rax]
14026ab26  mov      rdx, qword ptr [rip + 0x2bf421a]

--- CONTEXT NEW anchor=0x14030056d cmp=0x14030056d fn=0x1403001c0 path=other --- 97 bytes from 0x14030054c (compare-32=0x14030054d; boundary aligned)
14030054c  lea      rax, [rsi + 0x29e0]
140300553  xor      edx, edx
140300555  cmp      qword ptr [rsi + 0x29e0], -1
14030055d  cmovne   rdx, rax
140300561  lea      rcx, [rsi + 0x4c0]
140300568  call     0x140ad22c0
14030056d  cmp      qword ptr [rsi + 0xb510], 1
140300575  setne    al
140300578  and      al, byte ptr [rsi + 0x18d73]
14030057e  mov      byte ptr [rsi + 0x18d75], al
140300584  movzx    eax, byte ptr [rsi + 0x75c]
14030058b  cmp      al, 0xff
14030058d  je       0x1403005f8
14030058f  movups   xmm0, xmmword ptr [rsi + 0x74c]
140300596  movups   xmmword ptr [rsp + 0x2cc], xmm0
14030059e  movaps   xmm0, xmmword ptr [rsi + 0x740]
1403005a5  movaps   xmmword ptr [rsp + 0x2c0], xmm0

--- CONTEXT NEW anchor=0x1403112e9 cmp=0x1403112e9 fn=0x14030f390 path=other --- 100 bytes from 0x1403112c5 (compare-32=0x1403112c9; boundary aligned)
1403112c5  lea      rdx, [rdi + 0x1a20]
1403112cc  mov      r8, rbx
1403112cf  mov      r9, rsi
1403112d2  mov      r15, qword ptr [rsp + 0x38]
1403112d7  mov      r13, rbp
1403112da  call     0x140ce8820
1403112df  cmp      byte ptr [rsp + 0x355], 3
1403112e7  jne      0x140311303
1403112e9  cmp      dword ptr [rdi + 0xb510], 1
1403112f0  jne      0x1403113ae
1403112f6  cmp      byte ptr [rdi + 0xb720], 0
1403112fd  je       0x1403113ae
140311303  cmp      qword ptr [rdi + 0x5280], 0
14031130b  jne      0x1403113ae
140311311  mov      rsi, qword ptr [rip + 0x23ae488]
140311318  cmp      qword ptr [rsi], 0
14031131c  je       0x140311326
14031131e  mov      r12b, 1
140311321  call     0x1425ca600
140311326  mov      esi, dword ptr [rsi + 0x18]

--- CONTEXT NEW anchor=0x14031a7b5 cmp=0x14031a7c2 fn=0x140319d80 path=other --- 98 bytes from 0x14031a7a0 (compare-32=0x14031a7a2; boundary aligned)
14031a7a0  movsd    xmm1, qword ptr [rsp + 0x50]
14031a7a6  movaps   xmm7, xmm6
14031a7a9  unpcklps xmm7, xmm0
14031a7ac  addps    xmm7, xmm1
14031a7af  addss    xmm6, dword ptr [rsp + 0x58]
14031a7b5  mov      r14, qword ptr [rdi + 0xb510]
14031a7bc  cmp      r14, -1
14031a7c0  je       0x14031a828
14031a7c2  cmp      r14d, 1
14031a7c6  je       0x14031a7dc
14031a7c8  lea      rdx, [rdi + 0xb518]
14031a7cf  lea      rcx, [rsp + 0x88]
14031a7d7  call     0x142604450
14031a7dc  mov      eax, dword ptr [rsp + 0x28]
14031a7e0  mov      dword ptr [rsp + 0x54], eax
14031a7e4  mov      qword ptr [rsp + 0x68], r14
14031a7e9  movdqu   xmm0, xmmword ptr [rsp + 0x88]
14031a7f2  movdqu   xmmword ptr [rsp + 0x70], xmm0
14031a7f8  mov      rax, qword ptr [rsp + 0x98]

--- CONTEXT NEW anchor=0x14033e930 cmp=0x14033e93d fn=0x14032fcf0 path=per-frame world update --- 96 bytes from 0x14033e91d (compare-32=0x14033e91d; boundary aligned)
14033e91d  mov      rax, qword ptr [rsp + 0x48]
14033e922  cmp      byte ptr [rax + 0x11280], 0
14033e929  jne      0x14033e950
14033e92b  mov      rax, qword ptr [rsp + 0x48]
14033e930  mov      rax, qword ptr [rax + 0xb510]
14033e937  cmp      rax, -1
14033e93b  je       0x14033e9a9
14033e93d  cmp      eax, 1
14033e940  jne      0x14033e96f
14033e942  nop      word ptr cs:[rax + rax]
14033e950  mov      rcx, qword ptr [rsp + 0x48]
14033e955  mov      rdx, r15
14033e958  call     0x1400f15a0
14033e95d  add      rbp, 0xc
14033e961  cmp      rbp, rbx
14033e964  jne      0x14033e7c0
14033e96a  jmp      0x14033ea82
14033e96f  cmp      eax, 2
14033e972  jne      0x14033e9a9
14033e974  mov      rax, qword ptr [rsp + 0x48]

--- CONTEXT NEW anchor=0x14037c967 cmp=0x14037c967 fn=0x14037c6f0 path=other --- 99 bytes from 0x14037c944 (compare-32=0x14037c947; boundary aligned)
14037c944  jmp      0x14037ca76
14037c949  mov      r12, r8
14037c94c  lea      rcx, [rsp + 0x50]
14037c951  mov      rdx, rdi
14037c954  mov      r8, rbx
14037c957  call     0x1407d6740
14037c95c  cmp      byte ptr [rsp + 0x50], 0
14037c961  je       0x14037ca76
14037c967  cmp      dword ptr [rsi + 0xb510], 1
14037c96e  je       0x14037ca61
14037c974  movsd    xmm6, qword ptr [rsp + 0x54]
14037c97a  movss    xmm9, dword ptr [rsp + 0x5c]
14037c981  movaps   xmm0, xmm9
14037c985  shufps   xmm0, xmm6, 0x30
14037c989  movaps   xmm7, xmm6
14037c98c  shufps   xmm7, xmm0, 0x84
14037c990  mov      ebp, dword ptr [rsp + 0x54]
14037c994  mov      dword ptr [rsp + 0x50], ebp
14037c998  pshufd   xmm8, xmm7, 0xe9
14037c99e  movq     qword ptr [rsp + 0x54], xmm8

--- CONTEXT NEW anchor=0x1403824a4 cmp=0x1403824ab fn=0x14037d1a0 path=item use update --- 100 bytes from 0x140382487 (compare-32=0x14038248b; boundary aligned)
140382487  cmp      qword ptr [rdx + 0xaf38], 0
14038248f  sete     cl
140382492  or       cl, al
140382494  xor      esi, esi
140382496  cmp      cl, 1
140382499  jne      0x1403824f6
14038249b  cmp      byte ptr [rdx + 0xf9e4], 0
1403824a2  je       0x1403824f6
1403824a4  mov      rax, qword ptr [rdx + 0xb510]
1403824ab  cmp      eax, 1
1403824ae  jne      0x1403824f6
1403824b0  cmp      byte ptr [rdx + 0xf9ec], 0
1403824b7  je       0x1403824f6
1403824b9  cmp      byte ptr [rdx + 0xf9e6], 0
1403824c0  je       0x1403824f6
1403824c2  cmp      byte ptr [rdx + 0x11299], 0
1403824c9  je       0x1403824f6
1403824cb  mov      rax, qword ptr [rsp + 0x50]
1403824d0  lea      rcx, [rax + 0x3a80]
1403824d7  lea      rdx, [rsp + 0x1e0]
1403824df  call     0x14043d3b0
1403824e4  and      eax, 0xffc0

--- CONTEXT NEW anchor=0x1403b544c cmp=0x1403b5453 fn=0x1403b3710 path=other --- 96 bytes from 0x1403b5433 (compare-32=0x1403b5433; boundary aligned)
1403b5433  movaps   xmmword ptr [rsp + 0x8d0], xmm1
1403b543b  movdqa   xmmword ptr [rsp + 0x8c0], xmm0
1403b5444  movaps   xmmword ptr [rsp + 0x900], xmm4
1403b544c  lea      rax, [rsi + 0xb510]
1403b5453  cmp      dword ptr [rax], 1
1403b5456  jne      0x1403b5466
1403b5458  mov      qword ptr [rsp + 0x80], 0
1403b5464  jmp      0x1403b5495
1403b5466  cmp      qword ptr [rsi + 0x29e0], -1
1403b546e  mov      eax, 1
1403b5473  mov      qword ptr [rsp + 0x80], rax
1403b547b  je       0x1403b5486
1403b547d  mov      rax, qword ptr [rsi + 0x2b20]
1403b5484  jmp      0x1403b548d
1403b5486  mov      rax, qword ptr [rsi + 0x19c48]

--- CONTEXT NEW anchor=0x140401014 cmp=0x140401014 fn=0x1403ff380 path=other --- 99 bytes from 0x140400ff1 (compare-32=0x140400ff4; boundary aligned)
140400ff1  mov      rcx, qword ptr [rax + 0x10]
140400ff5  mov      rdx, qword ptr [rax + 0x18]
140400ff9  call     0x140429440
140400ffe  mov      r14, rax
140401001  test     r14b, 1
140401005  jne      0x140401a37
14040100b  shr      r14, 0x20
14040100f  jmp      0x140401524
140401014  cmp      dword ptr [rbx + 0xb510], 1
14040101b  je       0x140401035
14040101d  lea      rcx, [rbx + 0x1570]
140401024  mov      dx, 0x1f4
140401028  call     0x1418a8900
14040102d  test     eax, eax
14040102f  je       0x14040206f
140401035  mov      rcx, rbx
140401038  call     0x140404ae0
14040103d  jmp      0x14040206f
140401042  xor      ebp, ebp
140401044  jmp      0x140401a58
140401049  lea      rcx, [rsp + 0x30]
14040104e  mov      rdx, qword ptr [rsp + 0x28]

--- CONTEXT NEW anchor=0x1404769c7 cmp=0x1404769d4 fn=0x1404769c0 path=other --- 96 bytes from 0x1404769c0 (compare-32=0x1404769b4; boundary aligned)
1404769c0  push     rsi
1404769c1  push     rdi
1404769c2  push     rbx
1404769c3  sub      rsp, 0x70
1404769c7  mov      rsi, qword ptr [rcx + 0xb510]
1404769ce  cmp      rsi, -1
1404769d2  je       0x140476a37
1404769d4  cmp      esi, 1
1404769d7  je       0x1404769fc
1404769d9  lea      rax, [rcx + 0xb518]
1404769e0  lea      r8, [rsp + 0x58]
1404769e5  mov      rdi, rcx
1404769e8  mov      rcx, r8
1404769eb  mov      rbx, rdx
1404769ee  mov      rdx, rax
1404769f1  call     0x142604450
1404769f6  mov      rdx, rbx
1404769f9  mov      rcx, rdi
1404769fc  mov      qword ptr [rsp + 0x30], rsi
140476a01  movups   xmm0, xmmword ptr [rsp + 0x58]
140476a06  movups   xmmword ptr [rsp + 0x38], xmm0
140476a0b  mov      rax, qword ptr [rsp + 0x68]
140476a10  mov      qword ptr [rsp + 0x48], rax
140476a15  mov      rax, qword ptr [rdx]
140476a18  mov      qword ptr [rsp + 0x24], rax
140476a1d  mov      eax, dword ptr [rdx + 8]

--- CONTEXT NEW anchor=0x14047d54b cmp=0x14047d55a fn=0x14047d410 path=other --- 97 bytes from 0x14047d539 (compare-32=0x14047d53a; boundary aligned)
14047d539  cmp      dword ptr [rcx + 0xb510], -1
14047d540  je       0x14047d59f
14047d542  cmp      byte ptr [rcx + 0xb720], 1
14047d549  jne      0x14047d59f
14047d54b  mov      rax, qword ptr [rcx + 0xb510]
14047d552  xor      edx, edx
14047d554  cmp      rax, -1
14047d558  je       0x14047d5a1
14047d55a  cmp      eax, 1
14047d55d  je       0x14047d5a1
14047d55f  mov      dl, 1
14047d561  cmp      eax, 2
14047d564  jne      0x14047d5a1
14047d566  cmp      qword ptr [rcx + 0xb528], 0xf
14047d56e  jb       0x14047d5a1
14047d570  mov      rax, qword ptr [rcx + 0xb520]
14047d577  mov      rdx, qword ptr [rip + 0x29e17c2]
14047d57e  xor      rdx, qword ptr [rax]
14047d581  mov      r8, qword ptr [rip + 0x29e17bf]
14047d588  xor      r8, qword ptr [rax + 7]
14047d58c  or       r8, rdx
14047d58f  setne    dl
14047d592  lea      rsi, [rcx + 0x53d0]

--- CONTEXT NEW anchor=0x1404cf608 cmp=0x1404cf615 fn=0x1404cbf90 path=other --- 96 bytes from 0x1404cf5f5 (compare-32=0x1404cf5f5; boundary aligned)
1404cf5f5  mov      ebp, 1
1404cf5fa  jmp      0x1404cf932
1404cf5ff  cmp      byte ptr [rsi + 0x5aba], 1
1404cf606  jne      0x1404cf632
1404cf608  mov      rax, qword ptr [rsi + 0xb510]
1404cf60f  cmp      rax, -1
1404cf613  je       0x1404cf632
1404cf615  cmp      eax, 1
1404cf618  je       0x1404cf632
1404cf61a  lea      rcx, [rsi + 0xb510]
1404cf621  call     0x1416312c0
1404cf626  test     al, al
1404cf628  jne      0x1404cf632
1404cf62a  mov      rcx, rsi
1404cf62d  call     0x1404d0510
1404cf632  mov      qword ptr [rsi + 0x3c40], 0
1404cf63d  jmp      0x1404cfb81
1404cf642  mov      rdi, qword ptr [rsi + 0x58b8]
1404cf649  mov      rbx, qword ptr [rsi + 0x58c0]
```

## Notes on the three KNOWN sites and non-branching compares

- `0x14010ab29` (`fn 0x14010aab0`, target picker): `lea rsi, [rdx + 0xb510]` at
  `0x14010ab07`, then `cmp dword ptr [rsi], 1` at `0x14010ab29`; `je 0x14010ab3b` at
  `0x14010ab2c` returns the `-1` target.
- `0x14010c084` (`fn 0x14010bd30`, received damage): `mov rax, qword ptr [r9 + 0xb510]`
  at known `0x14010c07d`, then `cmp eax, 1` at `0x14010c084`; `je 0x14010d19f` at
  `0x14010c087`.
- `0x14036b07f` (`fn 0x14032fcf0`, hit resolution): the known address `0x14036b060` is the
  `mov rax, qword ptr [rcx + 0xb510]` / `cmp eax, -1` guard; the Hall compare is the lea
  sequence `0x14036b070 lea rsi, [rcx + 0xb510]` ... `0x14036b07f cmp qword ptr [rsi], 1`
  (`jne 0x14036d0a5` at `0x14036b088`).
- `0x1401cb805` and `0x14030056d` have no conditional jump in the 16 bytes after the
  compare: they materialize a boolean instead (`sete byte ptr [rsp + 0x3f]` at
  `0x1401cb809`; `setne al; and al, byte ptr [rsi + 0x18d73]; mov byte ptr [rsi + 0x18d75], al`
  at `0x140300575..0x14030057e`).

## Input/attack-path ranges checked

- `0x14032fcf0..0x140371528` (per-frame world update): NEW `0x14033e930`/`0x14033e93d` and
  KNOWN `0x14036b070`/`0x14036b07f` (`fn 0x14032fcf0`).
- `0x14037d1a0..0x14038d230` (item use update): NEW `0x1403824a4`/`0x1403824ab`
  (`fn 0x14037d1a0`). Here `cmp eax, 1; jne 0x1403824f6` skips the block at
  `0x1403824b0..` when the kind is not 1, i.e. the block is entered only for kind == 1.
- `0x1402d2700..0x1402eb2d5` (key/button input handler): no compare against 1. Its three
  `client+0xb510` uses are all `-1` compares: `0x1402d5ad1` (`48 83 be 10 b5 00 00 ff`),
  `0x1402d5ae1` (`83 be 10 b5 00 00 ff`), `0x1402dbe77` (`48 8b 8e 10 b5 00 00`
  followed by `48 83 f9 ff`).
- `0x1403a39a0..0x1403a4bcf`: no `client+0xb510` use at all (nearest use-bearing function
  is `0x140396330..0x1403a2def`).
- `0x140312ae0..0x140313528`: no `client+0xb510` use at all (nearest is
  `0x140312960..0x140312add`, whose only use `0x140312a42` compares against `-1`).

## Completeness checks

- `_re.field_funcs` reported 462 `[reg+0xb510]` uses in 224 functions; all 462 lines were
  parsed (`--uses 40` exceeded the largest per-function count, which is 14).
- Raw `.text` scan for direct `cmp [reg+0xb510], 1` encodings (`83`/`81` forms with
  optional REX) found 0 sites beyond the list (all verified with `_re.disx_window`).
- SIB-form accesses (`[r12+0xb510]`/`[rsp+0xb510]`, bytes `24 10 b5 00 00`) do not occur
  in `.text` (0 matches).
- A wide prefilter pass found no load-then-compare against 1 beyond 12 bytes (checked to
  48) and no lea-then-`cmp [reg],1` beyond 48 bytes (checked to 160).

## Factual summary

There are **24 Hall-kind compares** (`client+0xb510 == 1`) in the 2301 client, spread over
**23 functions**: 3 are the already-known hooked sites (`0x14010ab29` in `0x14010aab0`,
`0x14010c07d`/compare `0x14010c084` in `0x14010bd30`, and `0x14036b070`/compare
`0x14036b07f` in `0x14032fcf0`) and 21 are NEW, in `0x1400f90e0`, `0x14010b710`,
`0x1401718b0`, `0x1401a2af0`, `0x1401a7930`, `0x1401cab20`, `0x140225c00`, `0x140247da0`,
`0x140249af0`, `0x14026a1a0`, `0x1403001c0`, `0x14030f390`, `0x140319d80`, `0x14032fcf0`,
`0x14037c6f0`, `0x14037d1a0`, `0x1403b3710`, `0x1403ff380`, `0x1404769c0`, `0x14047d410`
and `0x1404cbf90`. Of the NEW sites, **none** is in the key/button input handler
(`0x1402d2700..0x1402eb2d5`, whose three `client+0xb510` uses all compare against `-1`);
**one** NEW site is in the item-use update (`0x14037d1a0..0x14038d230`): `0x1403824a4`
`mov rax, qword ptr [rdx + 0xb510]` / `0x1403824ab` `cmp eax, 1` / `0x1403824ae`
`jne 0x1403824f6`, which enters the following block only when the kind is 1; and **one**
NEW site is in the per-frame world update (`0x14032fcf0..0x140370528`): `0x14033e930`
`mov rax, qword ptr [rax + 0xb510]` / `0x14033e93d` `cmp eax, 1` / `0x14033e940`
`jne 0x14033e96f`. The adjacent unlabelled function `0x14037c6f0` (called/placed just
before the item-use update) has another NEW Hall check at `0x14037c967`
`cmp dword ptr [rsi + 0xb510], 1` / `0x14037c96e je 0x14037ca61`.
