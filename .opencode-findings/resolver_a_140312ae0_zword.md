# Zword decompile of `sub_140312ae0` ("hit resolver A")

Binary: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` (image base 0x140000000)
Function: `0x140312ae0` (ends at `0x140313528`)
Output file: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\decompiled\zword\2301\resolver_a_140312ae0.c` (320 lines, 19700 bytes)

Command run (cwd `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`):

```
Set-Location 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble'
$exe = 'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe'
& .\_re\zd.ps1 -Addr 0x140312ae0 -Name resolver_a_140312ae0 -Exe $exe 2>&1 | ForEach-Object { [string]$_ }
Get-ChildItem _re\decompiled\zword\2301 -Filter 'resolver_a_140312ae0*' | ForEach-Object { '{0}  {1} bytes' -f $_.Name, $_.Length }
```

Raw output:

```
C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\decompiled\zword\2301\resolver_a_140312ae0.c  320 lines  status partial/partial  confidence 
resolver_a_140312ae0.c  19700 bytes
```

## Step 2 - status line

```
C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\decompiled\zword\2301\resolver_a_140312ae0.c  320 lines  status partial/partial  confidence 
```

(The `confidence` summary string printed by `_re\zd.ps1` is empty; the template is `'{0}  {1} lines  status {2}/{3}  confidence {4}' -f $file, $all.Count, $j.status, $j.analysis_status, $j.decompilation.confidence.summary`.)

## Step 3 - whole pseudocode file, verbatim, with line numbers

```
1: struct s_140312ae0_1 {
2:     uint8_t pad_0[0x1c];
3:     uint8_t field_1c;
4:     uint8_t pad_1d[3];
5:     uint32_t field_20;
6:     uint32_t field_24;
7:     uint32_t field_28;
8:     uint8_t field_2c;
9: };
10: // assumes: microsoft_x64 at 26 calls with inferred arguments; saves of r15, r14, r13, r12, rsi, rdi, rbp, rbx, xmm15, xmm14, xmm13, xmm12, xmm11, xmm10, xmm9, xmm8, xmm7, xmm6 not shown
11: void sub_140312ae0(uint64_t rcx, uint8_t *rdx, uint8_t r8, uint8_t r9, uint8_t stack_28) {
12:     extern uint32_t g_1426d4a10, g_1426d4a14;
13:     bool v47;
14:     uint32_t v54;
15:     uint64_t v55, v87, v88;
16:     uint128_t v45, v49, v50, v53, v56, v70, v71, v72, v73, v74, v75;
17:     struct s_140312ae0_1 *v76;
18:     *(uint8_t*)(rsp - 0x207) = r8;
19:     *(uint8_t*)(rsp - 0x206) = r9;
20:     if (rdx[0x1a55b] != 1 || rdx[0x1a542] != 0 || rdx[0x35f0] != 0xff || rdx[0x3528] != 2) {
21:         *(uint8_t*)(rcx + 0x2c) = 2;
22:         return;
23:     }
24:     *(uint64_t*)(rsp - 0x130) = rcx;
25:     uint8_t v1 = stack_28;
26:     sub_1400e1c60(rsp - 0x128, rdx, 0x10, 9) /* arguments inferred */;
27:     uint32_t v2 = *(uint32_t*)(rsp - 0x100);
28:     sub_1426251c0(/*float*/ *(uint32_t*)(rsp - 0x104), rsp - 0x154, rsp - 0x158) /* arguments inferred */;
29:     uint128_t v3 = *(uint128_t*)&g_1426d4a00;
30:     uint128_t v4 = (uint128_t)*(uint32_t*)(rsp - 0x154) ^ v3;
31:     sub_1426251c0(/*float*/ v2, rsp - 0x200, rsp - 0x15c) /* arguments inferred */;
32:     uint128_t v5 = (uint128_t)*(uint32_t*)(rsp - 0x15c);
33:     uint128_t v6 = __x86_float_bits32_multiply__xmm7(mxcsr=mxcsr, xmm7=v4, src=(uint32_t)v5);
34:     uint128_t v7 = (uint128_t)*(uint32_t*)(rsp - 0x200);
35:     uint128_t v8 = __x86_float_bits32_multiply__xmm11(mxcsr=mxcsr, xmm11=(uint128_t)*(uint32_t*)(rsp - 0x158) ^ v3, src=(uint32_t)v5);
36:     *(uint32_t*)(rsp - 0x204) = v6;
37:     uint128_t v9 = (uint128_t)*(uint32_t*)(rsp - 0xf0);
38:     uint128_t v10 = __x86_float_bits32_multiply__xmm9(mxcsr=mxcsr, xmm9=v6, src=(uint32_t)v9);
39:     uint128_t v11 = __x86_float_bits32_multiply__xmm10(mxcsr=mxcsr, xmm10=v7, src=(uint32_t)v9);
40:     uint128_t v12 = __x86_float_bits32_multiply__xmm6(mxcsr=mxcsr, xmm6=v9, src=(uint32_t)v8);
41:     uint128_t v13 = __x86_float_bits32_add__xmm9(mxcsr=mxcsr, xmm9=v10, src=*(uint32_t*)(rsp - 0x248 + 0x138));
42:     uint128_t v14 = __x86_float_bits32_add__xmm10(mxcsr=mxcsr, xmm10=v11, src=*(uint32_t*)(rsp - 0x248 + 0x13c));
43:     uint128_t v15 = __x86_float_bits32_add__xmm6(mxcsr=mxcsr, xmm6=v12, src=*(uint32_t*)(rsp - 0x248 + 0x140));
44:     *(uint32_t*)(rsp - 0x1fc) = v8;
45:     *(uint32_t*)(rsp - 0x1f8) = v13;
46:     *(uint32_t*)(rsp - 0x1f4) = v14;
47:     *(uint32_t*)(rsp - 0x1f0) = v15;
48:     uint128_t v16 = (uint128_t)*(uint32_t*)(rdx + 0x19f34);
49:     uint128_t v17 = __x86_float_bits32_subtract__xmm1(mxcsr=mxcsr, xmm1=(uint128_t)*(uint32_t*)(rdx + 0x19f30), src=(uint32_t)v16);
50:     uint128_t v18 = __x86_float_bits32_add__xmm1(mxcsr=mxcsr, xmm1=v17, src=(uint32_t)v16);
51:     uint128_t v19 = (uint128_t)*(uint32_t*)(rdx + 0x19f24);
52:     uint128_t v20 = (uint128_t)*(uint32_t*)(rdx + 0x19f28);
53:     if (rdx[0x19fab] != 0) v18 = __x86_float_bits32_subtract__xmm3(mxcsr=mxcsr, xmm3=(uint128_t)g_1426d4a10, src=(uint32_t)v18);
54:     uint128_t v21 = __x86_float_bits32_subtract__xmm0(mxcsr=mxcsr, xmm0=v19, src=(uint32_t)v20);
55:     uint128_t v22 = __x86_float_bits32_add__xmm0(mxcsr=mxcsr, xmm0=v21, src=(uint32_t)v20);
56:     uint128_t v23 = __x86_float_bits32_add__xmm0(mxcsr=mxcsr, xmm0=v22, src=(uint32_t)v18);
57:     uint128_t v24 = __x86_float_bits32_multiply__xmm2(mxcsr=mxcsr, xmm2=(uint128_t)*(uint32_t*)(rdx + 0x19f08), src=(uint32_t)0);
58:     uint128_t v25 = __x86_float_bits32_add__xmm2(mxcsr=mxcsr, xmm2=v24, src=*(uint32_t*)((uint64_t)rdx + 0x19efc));
59:     uint128_t v26 = __x86_float_bits32_multiply__xmm3(mxcsr=mxcsr, xmm3=(uint128_t)*(uint32_t*)(rdx + 0x19f04), src=(uint32_t)0);
60:     uint128_t v27 = __x86_float_bits32_add__xmm3(mxcsr=mxcsr, xmm3=v26, src=*(uint32_t*)((uint64_t)rdx + 0x19ef8));
61:     uint128_t v28 = __x86_float_bits32_add__xmm3(mxcsr=mxcsr, xmm3=v27, src=(uint32_t)v23);
62:     uint128_t v29 = __x86_float_bits32_multiply__xmm0(mxcsr=mxcsr, xmm0=v23, src=(uint32_t)0);
63:     uint128_t v30 = __x86_float_bits32_multiply__xmm1(mxcsr=mxcsr, xmm1=0, src=*(uint32_t*)((uint64_t)rdx + 0x19f00));
64:     uint128_t v31 = __x86_float_bits32_add__xmm1(mxcsr=mxcsr, xmm1=v30, src=*(uint32_t*)((uint64_t)rdx + 0x19ef4));
65:     uint128_t v32 = __x86_float_bits32_add__xmm1(mxcsr=mxcsr, xmm1=v31, src=(uint32_t)v29);
66:     uint128_t v33 = __x86_float_bits32_add__xmm0(mxcsr=mxcsr, xmm0=v29, src=(uint32_t)v25);
67:     uint128_t v34 = __x86_float_bits32_subtract__xmm2(mxcsr=mxcsr, xmm2=v13, src=(uint32_t)v32);
68:     uint128_t v35 = __x86_float_bits32_subtract__xmm1(mxcsr=mxcsr, xmm1=v14, src=(uint32_t)v28);
69:     uint128_t v36 = __x86_float_bits32_subtract__xmm3(mxcsr=mxcsr, xmm3=v15, src=(uint32_t)v33);
70:     uint128_t v37 = __x86_float_bits32_multiply__xmm2(mxcsr=mxcsr, xmm2=v34, src=(uint32_t)v34);
71:     uint128_t v38 = __x86_float_bits32_multiply__xmm1(mxcsr=mxcsr, xmm1=v35, src=(uint32_t)v35);
72:     uint128_t v39 = __x86_float_bits32_add__xmm1(mxcsr=mxcsr, xmm1=v38, src=(uint32_t)v37);
73:     uint128_t v40 = __x86_float_bits32_multiply__xmm3(mxcsr=mxcsr, xmm3=v36, src=(uint32_t)v36);
74:     uint128_t v41 = __x86_float_bits32_add__xmm3(mxcsr=mxcsr, xmm3=v40, src=(uint32_t)v39);
75:     uint128_t v42 = __x86_float_bits32_square_root__xmm12(mxcsr=mxcsr, xmm12=0, src=(uint32_t)v41);
76:     bool v43 = v1 == 0;
77:     if (v43) {
78:         sub_140374df0(rdx) /* arguments inferred */;
79:         uint128_t v44 = __result_xmm0();
80:         v45 = __x86_float_bits32_maximum__xmm0(mxcsr=mxcsr, xmm0=v44, src=*(uint32_t*)0x1426d4a18);
81:     } else {
82:         v45 = (uint128_t)g_1426d4a14;
83:     }
84:     uint128_t v46 = __x86_float_bits32_add__xmm12(mxcsr=mxcsr, xmm12=v42, src=(uint32_t)v45);
85:     *(uint32_t*)(rsp - 0x1ec) = v46;
86:     if (rdx[0x19fa8] != 0x10 || (rdx[0x19fa9] & 2) == 0) {
87:         v47 = 0;
88:     } else {
89:         if (*(uint64_t*)(rdx + 0x1950) >= *(uint64_t*)(rdx + 0x1580)) {
90:             sub_1426105be(*(uint64_t*)(rdx + 0x1950), *(uint64_t*)(rdx + 0x1580), &g_1426e37c8) /* arguments inferred */;
91:             __no_fallthrough(); /* inferred after call */
92:         }
93:         v47 = *(uint8_t*)(sub_1407de0a0(*(uint16_t*)(*(uint64_t*)(rdx + 0x1578) + (*(uint64_t*)(rdx + 0x1950) << 5) + 0x14), /*?*/ *(uint64_t*)(rdx + 0x1580)) /* arguments inferred */ + 0x20) == 1;
94:     }
95:     *(uint8_t*)(rsp - 0x205) = v47;
96:     if (v43) {
97:         *(uint64_t*)(rsp - 0x1d8) = (uint64_t)rdx;
98:         *(uint64_t*)(rsp - 0x1d0) = rsp - 0x1f8;
99:         *(uint64_t*)(rsp - 0x1c8) = rsp - 0x204;
100:         *(uint64_t*)(rsp - 0x1c0) = rsp - 0x1ec;
101:         *(uint64_t*)(rsp - 0x1b8) = rsp - 0x207;
102:         *(uint64_t*)(rsp - 0x1b0) = rsp - 0x206;
103:         *(uint64_t*)(rsp - 0x1a8) = rsp - 0x205;
104:         flags_t v48 = __x86_float_bits32_compare_unordered__flags(mxcsr=mxcsr, xmm0=(uint128_t)*(uint32_t*)(rdx + 0x3920), src=*(uint32_t*)0x1426d4a1c);
105:         if (__x86_cond_be(v48)) {
106:             sub_14003f510(rsp - 0x150, rsp - 0x1d8, 0) /* arguments inferred */;
107:         } else {
108:             sub_14003f510(rsp - 0x198, rsp - 0x1d8, 1) /* arguments inferred */;
109:             sub_140001900(rsp - 0x150, rsp - 0x198, rsp - 0x1d8) /* arguments inferred */;
110:         }
111:         if (*(uint8_t*)(rsp - 0x134) == 0xff) {
112:             v49 = (uint128_t)*(uint32_t*)(rsp - 0x1ec);
113:             v50 = v49;
114:         } else {
115:             v49 = (uint128_t)*(uint32_t*)(rsp - 0x138);
116:             *(uint128_t*)(rsp - 0x1cc) = *(uint128_t*)(rsp - 0x144);
117:             *(uint128_t*)(rsp - 0x1d8) = *(uint128_t*)(rsp - 0x150);
118:             *(uint16_t*)(rsp - 0x1bb) = *(uint16_t*)(rsp - 0x133);
119:             *(uint8_t*)(rsp - 0x1b9) = *(uint8_t*)(rsp - 0x131);
120:             *(uint8_t*)(rsp - 0x1bc) = *(uint8_t*)(rsp - 0x134);
121:             if ((uint8_t)sub_14003f5e0(rdx, rsp - 0x1d8) /* arguments inferred */ == 0) {
122:                 v50 = v49;
123:             } else {
124:                 *(uint32_t*)(rsp - 0x1e0) = *(uint32_t*)(rsp - 0x1f0);
125:                 *(uint64_t*)(rsp - 0x1e8) = *(uint64_t*)(rsp - 0x1f8);
126:                 *(uint32_t*)(rsp - 0x190) = *(uint32_t*)(rsp - 0x1fc);
127:                 *(uint64_t*)(rsp - 0x198) = *(uint64_t*)(rsp - 0x204);
128:                 *(uint32_t*)(rsp - 0x228) = *(uint32_t*)(rsp - 0x1ec);
129:                 sub_14193a130(rsp - 0x1d8, rdx + 0x3a80, rsp - 0x1e8, rsp - 0x198, /*?*/ *(uint32_t*)(rsp - 0x1ec)) /* arguments inferred */;
130:                 v50 = (uint128_t)*(uint32_t*)(*(uint8_t*)(rsp - 0x1bc) == 0xff ? rsp - 0x1ec : rsp - 0x1c0);
131:             }
132:         }
133:     } else {
134:         *(uint32_t*)(rsp - 0x190) = *(uint32_t*)(rsp - 0x1f0);
135:         *(uint64_t*)(rsp - 0x198) = *(uint64_t*)(rsp - 0x1f8);
136:         *(uint32_t*)(rsp - 0x1d0) = *(uint32_t*)(rsp - 0x1fc);
137:         *(uint64_t*)(rsp - 0x1d8) = *(uint64_t*)(rsp - 0x204);
138:         *(uint32_t*)(rsp - 0x228) = v46;
139:         *(uint8_t*)(rsp - 0x218) = *(uint8_t*)(rsp - 0x220) = 1;
140:         sub_141a8b230(rsp - 0x150, rdx + 0x3a80, rsp - 0x198, rsp - 0x1d8, /*?*/ (uint32_t)v46, /*?*/ 1, /*?*/ 1) /* arguments inferred */;
141:         v49 = (uint128_t)*(uint32_t*)(*(uint8_t*)(rsp - 0x134) != 0xff ? rsp - 0x138 : rsp - 0x1ec);
142:         v50 = v49;
143:     }
144:     *(uint32_t*)(rsp - 0x170) = *(uint32_t*)(rsp - 0x1f0);
145:     *(uint64_t*)(rsp - 0x178) = *(uint64_t*)(rsp - 0x1f8);
146:     *(uint32_t*)(rsp - 0x160) = *(uint32_t*)(rsp - 0x1fc);
147:     *(uint64_t*)(rsp - 0x168) = *(uint64_t*)(rsp - 0x204);
148:     uint32_t v51 = v50;
149:     *(uint32_t*)(rsp - 0x228) = v51;
150:     sub_140ab9ff0(rsp - 0x1d8, rdx + 0x18910, rsp - 0x178, rsp - 0x168, /*?*/ v51) /* arguments inferred */;
151:     if (*(uint8_t*)(rsp - 0x1d8) != 0) {
152:         uint128_t v52 = __x86_float_bits32_minimum__xmm0(mxcsr=mxcsr, xmm0=v50, src=(uint32_t)*(uint32_t*)(rsp - 0x1c8));
153:         __opaque("instruction semantics are not implemented");
154:         v53 = ((unknown_xmm14_14031310a ^ __u128(0xffffffffffffffff, 0xffffffffffffffff)) & v52) | (unknown_xmm14_14031310a & v50);
155:         if (!v43) goto L_140313125;
156:         v54 = v53;
157:         *(uint32_t*)(rsp - 0x228) = v54;
158:         sub_140aed650(rsp - 0x1d8, rdx + 0x4c0, rsp - 0x178, rsp - 0x168, /*?*/ v54) /* arguments inferred */;
159:         v55 = *(uint64_t*)(rsp - 0x1d8);
160:         v56 = (uint128_t)*(uint32_t*)(rsp - 0x1c8);
161:     } else if (v1 != 0) {
162:         v53 = v50;
163:         goto L_140313125;
164:     } else {
165:         v53 = v50;
166:         v54 = v53;
167:         *(uint32_t*)(rsp - 0x228) = v54;
168:         sub_140aed650(rsp - 0x1d8, rdx + 0x4c0, rsp - 0x178, rsp - 0x168, /*?*/ v54) /* arguments inferred */;
169:         v55 = *(uint64_t*)(rsp - 0x1d8);
170:         v56 = (uint128_t)*(uint32_t*)(rsp - 0x1c8);
171:     }
172: L_140313225:
173:     if ((v55 & 1) != 0) {
174:         __opaque("instruction semantics are not implemented");
175:         uint128_t v57 = __x86_float_bits32_minimum__xmm14(mxcsr=mxcsr, xmm14=v53, src=(uint32_t)v56);
176:         v53 = ((unknown_xmm0_14031322f ^ __u128(0xffffffffffffffff, 0xffffffffffffffff)) & v57) | (unknown_xmm0_14031322f & v53);
177:     }
178:     uint32_t v58 = v53;
179:     *(uint32_t*)(rsp - 0x228) = v58;
180:     sub_140257790(rsp - 0x1d8, rdx, rsp - 0x1f8, rsp - 0x204, /*?*/ v58) /* arguments inferred */;
181:     if (*(uint8_t*)(rsp - 0x1d8) != 0) {
182:         __opaque("instruction semantics are not implemented");
183:         uint128_t v59 = __x86_float_bits32_minimum__xmm14(mxcsr=mxcsr, xmm14=v53, src=(uint32_t)*(uint32_t*)(rsp - 0x1c8));
184:         v53 = ((unknown_xmm1_14031327d ^ __u128(0xffffffffffffffff, 0xffffffffffffffff)) & v59) | (unknown_xmm1_14031327d & v53);
185:     }
186:     uint8_t v60 = stack_28;
187:     *(uint32_t*)(rsp - 0x1e0) = *(uint32_t*)(rsp - 0x1f0);
188:     *(uint64_t*)(rsp - 0x1e8) = *(uint64_t*)(rsp - 0x1f8);
189:     *(uint32_t*)(rsp - 0x190) = *(uint32_t*)(rsp - 0x1fc);
190:     *(uint64_t*)(rsp - 0x198) = *(uint64_t*)(rsp - 0x204);
191:     uint32_t v61 = v53;
192:     *(uint32_t*)(rsp - 0x228) = v61;
193:     sub_14010aab0(rsp - 0x1d8, rdx, rsp - 0x1e8, rsp - 0x198, /*?*/ v61) /* arguments inferred */;
194:     if (*(uint64_t*)(rsp - 0x1d8) != 0xffffffffffffffff) {
195:         __opaque("instruction semantics are not implemented");
196:         uint128_t v62 = __x86_float_bits32_minimum__xmm14(mxcsr=mxcsr, xmm14=v53, src=(uint32_t)*(uint32_t*)(rsp - 0x1c0));
197:         v53 = ((unknown_xmm1_140313306 ^ __u128(0xffffffffffffffff, 0xffffffffffffffff)) & v62) | (unknown_xmm1_140313306 & v53);
198:         if (*(uint64_t*)(rsp - 0x1d8) != 0) sub_141ae8c70(*(uint64_t*)(rsp - 0x1d0), *(uint64_t*)(rsp - 0x1d8), 1) /* arguments inferred */;
199:     }
200:     if (v60 == 0) {
201:         __opaque("instruction semantics are not implemented");
202:         uint128_t v63 = __x86_float_bits32_minimum__xmm2(mxcsr=mxcsr, xmm2=v53, src=(uint32_t)v49);
203:         *(uint32_t*)(rsp - 0x1e0) = *(uint32_t*)(rsp - 0x1f0);
204:         *(uint64_t*)(rsp - 0x1e8) = *(uint64_t*)(rsp - 0x1f8);
205:         *(uint32_t*)(rsp - 0x190) = *(uint32_t*)(rsp - 0x1fc);
206:         *(uint64_t*)(rsp - 0x198) = *(uint64_t*)(rsp - 0x204);
207:         uint32_t v64 = ((unknown_xmm0_140313351 ^ __u128(0xffffffffffffffff, 0xffffffffffffffff)) & v63) | (unknown_xmm0_140313351 & v53);
208:         *(uint32_t*)(rsp - 0x220) = v64;
209:         *(uint64_t*)(rsp - 0x228) = rsp - 0x198;
210:         sub_141781b50(rsp - 0x1d8, rdx + 0x37b0, rdx + 0x3a80, rsp - 0x1e8, /*?*/ rsp - 0x198, /*?*/ v64) /* arguments inferred */;
211:         if (*(uint8_t*)(rsp - 0x1d8) != 0) {
212:             *(uint32_t*)(rsp - 0x190) = *(uint32_t*)(rsp - 0x1cc);
213:             *(uint64_t*)(rsp - 0x198) = *(uint64_t*)(rsp - 0x1d4);
214:             uint128_t v65 = (uint128_t)*(uint32_t*)(rsp - 0x1c8);
215:             uint64_t v66 = sub_1400053b0(rdx + 0x37b0, rsp - 0x198) /* arguments inferred */;
216:             if (v66 == 0) {
217:                 sub_142610440("no entry found for keysrc/multiplayer/portal_use.rs" /* 0x1426e2296 */, 0x16, 0x1426f6140) /* arguments inferred */;
218:                 __no_fallthrough(); /* inferred after call */
219:             }
220:             if ((uint8_t)sub_140b21ed0(v66) /* arguments inferred */ == 0) {
221:                 uint64_t v67 = sub_1400053b0(rdx + 0x37b0, rsp - 0x198) /* arguments inferred */;
222:                 if (v67 == 0) {
223:                     sub_142610440("no entry found for keysrc/multiplayer/portal_use.rs" /* 0x1426e2296 */, 0x16, 0x1426f6158) /* arguments inferred */;
224:                     __no_fallthrough(); /* inferred after call */
225:                 }
226:                 uint8_t v68 = sub_1417a0e30(v67) /* arguments inferred */;
227:                 flags_t v69 = __x86_float_bits32_compare_unordered__flags(mxcsr=mxcsr, xmm14=v53, src=(uint32_t)v65);
228:                 if ((uint8_t)((uint8_t)__x86_cond_a(v69) & v68) != 0) {
229:                     v70 = __x86_float_bits32_multiply__xmm7(mxcsr=mxcsr, xmm7=v6, src=(uint32_t)v65);
230:                     v71 = __x86_float_bits32_multiply__xmm8(mxcsr=mxcsr, xmm8=v7, src=(uint32_t)v65);
231:                     v72 = __x86_float_bits32_multiply__xmm11(mxcsr=mxcsr, xmm11=v8, src=(uint32_t)v65);
232:                     v73 = __x86_float_bits32_add__xmm9(mxcsr=mxcsr, xmm9=v13, src=(uint32_t)v70);
233:                     v74 = __x86_float_bits32_add__xmm10(mxcsr=mxcsr, xmm10=v14, src=(uint32_t)v71);
234:                     v75 = __x86_float_bits32_add__xmm6(mxcsr=mxcsr, xmm6=v15, src=(uint32_t)v72);
235:                     v76 = (struct s_140312ae0_1 *)*(uint64_t*)(rsp - 0x130);
236:                     v76->field_1c = 0xff;
237:                     v76->field_20 = v73;
238:                     v76->field_24 = v74;
239:                     v76->field_28 = v75;
240:                     v76->field_2c = 1;
241:                     return;
242:                 }
243:             } else {
244:                 flags_t v77 = __x86_float_bits32_compare_unordered__flags(mxcsr=mxcsr, xmm14=v53, src=(uint32_t)v65);
245:                 if (!__x86_cond_be(v77)) {
246:                     v70 = __x86_float_bits32_multiply__xmm7(mxcsr=mxcsr, xmm7=v6, src=(uint32_t)v65);
247:                     v71 = __x86_float_bits32_multiply__xmm8(mxcsr=mxcsr, xmm8=v7, src=(uint32_t)v65);
248:                     v72 = __x86_float_bits32_multiply__xmm11(mxcsr=mxcsr, xmm11=v8, src=(uint32_t)v65);
249:                     v73 = __x86_float_bits32_add__xmm9(mxcsr=mxcsr, xmm9=v13, src=(uint32_t)v70);
250:                     v74 = __x86_float_bits32_add__xmm10(mxcsr=mxcsr, xmm10=v14, src=(uint32_t)v71);
251:                     v75 = __x86_float_bits32_add__xmm6(mxcsr=mxcsr, xmm6=v15, src=(uint32_t)v72);
252:                     v76 = (struct s_140312ae0_1 *)*(uint64_t*)(rsp - 0x130);
253:                     v76->field_1c = 0xff;
254:                     v76->field_20 = v73;
255:                     v76->field_24 = v74;
256:                     v76->field_28 = v75;
257:                     v76->field_2c = 1;
258:                     return;
259:                 }
260:             }
261:         }
262:     }
263:     flags_t v78 = __x86_float_bits32_compare_unordered__flags(mxcsr=mxcsr, xmm13=v50, src=(uint32_t)v53);
264:     uint32_t *v79 = *(uint32_t **)(rsp - 0x130);
265:     if (__x86_cond_be(v78)) {
266:         uint128_t v80 = *(uint128_t*)(rsp - 0x150);
267:         *(uint128_t*)(v79 + 4 /* 0x10 bytes */) = *(uint128_t*)(rsp - 0x140);
268:         *(uint128_t*)v79 = v80;
269:         v53 = v49;
270:     } else {
271:         *(uint8_t*)(v79 + 7 /* 0x1c bytes */) = 0xff;
272:     }
273:     uint128_t v81 = __x86_float_bits32_multiply__xmm11(mxcsr=mxcsr, xmm11=v8, src=(uint32_t)v53);
274:     uint128_t v82 = __x86_float_bits32_add__xmm6(mxcsr=mxcsr, xmm6=v15, src=(uint32_t)v81);
275:     uint128_t v83 = __x86_float_bits32_multiply__xmm8(mxcsr=mxcsr, xmm8=v7, src=(uint32_t)v83);
276:     uint128_t v84 = __x86_float_bits32_add__xmm10(mxcsr=mxcsr, xmm10=v14, src=(uint32_t)v83);
277:     uint128_t v85 = __x86_float_bits32_multiply__xmm7(mxcsr=mxcsr, xmm7=v6, src=(uint32_t)v53);
278:     uint128_t v86 = __x86_float_bits32_add__xmm9(mxcsr=mxcsr, xmm9=v13, src=(uint32_t)v85);
279:     v79[8] = v86;
280:     v79[9] = v84;
281:     v79[0xa] = v82;
282:     *(uint8_t*)(v79 + 0xb /* 0x2c bytes */) = 0;
283:     return;
284: L_140313125:
285:     if (*(uint64_t*)(rdx + 0x4e0) == 0) {
286:         v55 = 0;
287:         v56 = xmm15;
288:     } else {
289:         v87 = *(uint64_t*)(rdx + 0x4d8);
290:         v88 = *(uint64_t*)(rdx + 0x4e0) * 0x360;
291:         v55 = 0;
292:         v56 = xmm15;
293:         while (true) {
294:             sub_140a8e540(rsp - 0x1d8, v87) /* arguments inferred */;
295:             if (*(uint32_t*)(rsp - 0x1d8) == 1) {
296:                 *(uint64_t*)(rsp - 0x188) = *(uint64_t*)(rsp - 0x1c4);
297:                 *(uint128_t*)(rsp - 0x198) = *(uint128_t*)(rsp - 0x1d4);
298:                 *(uint32_t*)(rsp - 0x1e0) = *(uint32_t*)(rsp - 0x170);
299:                 *(uint64_t*)(rsp - 0x1e8) = *(uint64_t*)(rsp - 0x178);
300:                 *(uint32_t*)(rsp - 0x1d0) = *(uint32_t*)(rsp - 0x160);
301:                 *(uint64_t*)(rsp - 0x1d8) = *(uint64_t*)(rsp - 0x168);
302:                 uint32_t v89 = v53;
303:                 *(uint32_t*)(rsp - 0x220) = v89;
304:                 *(uint64_t*)(rsp - 0x228) = rsp - 0x1d8;
305:                 *(uint32_t*)(rsp - 0x210) = 0;
306:                 *(uint8_t*)(rsp - 0x218) = 0;
307:                 uint64_t v90 = sub_140a8c4c0(v87, rdx + 0x3a80, rsp - 0x198, rsp - 0x1e8, /*?*/ rsp - 0x1d8, /*?*/ v89, /*?*/ 0, /*?*/ 0) /* arguments inferred */;
308:                 uint128_t v91 = __result_xmm0();
309:                 flags_t v92 = __x86_float_bits32_compare_unordered__flags(mxcsr=mxcsr, xmm15=v56, src=(uint32_t)v91);
310:                 bool v93 = (uint8_t)((((uint8_t)__x86_cond_be(v92) & v55) | (v90 ^ 0xff)) & 1);
311:                 if (v93 == 0) v56 = v91;
312:                 v55 = v93 == 0 ? 1 : v55;
313:             }
314:             v87 = v87 + 0x360;
315:             if (v88 == 0x360) break;
316:             v88 = v88 - 0x360;
317:         }
318:     }
319:     goto L_140313225;
320: }
```

## Step 4 - disassembly around the picker call `0x1403132ea` (window `0x1403132ba`, 80 bytes)

Command run:

```
$exe = 'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe'
$py = 'C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $py _re\disx_window.py $exe 0x1403132ba 80 2>&1 | ForEach-Object { [string]$_ }
```

Output, verbatim:

```
1403132ba  mov      eax, 0x48000000
1403132bf  mov      eax, dword ptr [rsp + 0x44]
1403132c3  mov      qword ptr [rsp + 0xb0], rax
1403132cb  movss    dword ptr [rsp + 0x20], xmm14
1403132d2  lea      rcx, [rsp + 0x70]
1403132d7  lea      r8, [rsp + 0x60]
1403132dc  lea      rdi, [rsp + 0xb0]
1403132e4  mov      rdx, rsi
1403132e7  mov      r9, rdi
1403132ea  call     0x14010aab0
1403132ef  mov      rdx, qword ptr [rsp + 0x70]
1403132f4  cmp      rdx, -1
1403132f8  je       0x140313337
1403132fa  movss    xmm0, dword ptr [rsp + 0x88]
140313303  movaps   xmm1, xmm0
```

(Note: the picker call is at `1403132ea: call 0x14010aab0`, matching `sub_14010aab0(...)` at pseudocode line 193.)

## Step 5 - early returns (text order)

Caveat: **text order is not necessarily execution order.** The pseudocode has opaque instructions (`__opaque("instruction semantics are not implemented")`), opaque computed jumps/flow merges (`goto L_140313125`, `L_140313225`, `L_140313125`, `__no_fallthrough()`), and Zword reports the function as `status partial/partial`, so control-flow paths (and where a return is reached at runtime) cannot be read purely from line order.

The line containing `sub_14010aab0(` is line **193**:

```
193:     sub_14010aab0(rsp - 0x1d8, rdx, rsp - 0x1e8, rsp - 0x198, /*?*/ v61) /* arguments inferred */;
```

Every `return` statement appearing before line 193 in the function text, with the `if` condition that leads to it:

1. **Line 22** - inside the `if` at line 20:

```
20:     if (rdx[0x1a55b] != 1 || rdx[0x1a542] != 0 || rdx[0x35f0] != 0xff || rdx[0x3528] != 2) {
21:         *(uint8_t*)(rcx + 0x2c) = 2;
22:         return;
23:     }
```

This is the only `return` before line 193. The other `return` statements are at lines 241, 258 and 283, all after line 193:

- Line 241, inside `if ((uint8_t)((uint8_t)__x86_cond_a(v69) & v68) != 0) {` (line 228), nested in `if ((uint8_t)sub_140b21ed0(v66) /* arguments inferred */ == 0) {` (line 220), `if (*(uint8_t*)(rsp - 0x1d8) != 0) {` (line 211), `if (v60 == 0) {` (line 200), `if (*(uint64_t*)(rsp - 0x1d8) != 0xffffffffffffffff) {` (line 194):
```
241:                     return;
```
- Line 258, inside `if (!__x86_cond_be(v77)) {` (line 245), in the `else` branch of line 220, nested in the same lines 211 / 200 / 194:
```
258:                     return;
```
- Line 283, unconditional at the end of the function body:
```
283:     return;
```
