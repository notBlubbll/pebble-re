// sub_14171bf00 @ 0x14171bf00  (C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe)
int64_t r15
int64_t var_8 = r15
int64_t r14
int64_t var_10 = r14
int64_t r13
int64_t var_18 = r13
int64_t r12
int64_t var_20 = r12
int64_t rsi
int64_t var_28 = rsi
int64_t rdi
int64_t var_30 = rdi
int64_t rbp
int64_t var_38 = rbp
int64_t rbx
int64_t var_40 = rbx
int64_t rax_1
int64_t rcx
int64_t rdx
int32_t r8
int64_t r9
int512_t zmm0
rax_1, rcx, rdx, r8, r9, zmm0 = "QPH="()
void* rsp_1 = &var_40 - rax_1
*(rsp_1 + 0x32f0) = arg3
*(rsp_1 + 0x32e0) = arg2
*(rsp_1 + 0x32d0) = arg1
*(rsp_1 + 0x150) = rcx
char rbx_1 = *(rsp_1 + 0x3378)
int32_t r10 = *(rsp_1 + 0x3370)
int32_t result
void* rcx_6
int64_t rcx_11
int64_t rdx_2
int64_t rdx_8
int64_t r8_3
int64_t r13_1
int64_t r14_3

switch (sx.q(jump_table_142680d6c[zx.q(r8)]) + &jump_table_142680d6c)
    case 0x14171bf60
        *(rsp_1 + 0x94) = r8
        *(rsp_1 + 0x20) = r10
        r9.b = 1
        "AWAVAUATVWUS"(nop)
        rdx_2 = *(rsp_1 + 0x1a80)

        if (rdx_2 == 0)
            goto label_14171c210

    label_14171c20b:
        sub_141777b20(*(rsp_1 + 0x1a88), rdx_2, 1)
    label_14171c210:
        int64_t rax_12 = *(rsp_1 + 0x1a98)

        if (rax_12 != 0)
            sub_141777b20(*(rsp_1 + 0x1aa0), rax_12 * 0x30, 8)

        int64_t rdx_15 = *(rsp_1 + 0x1ab0)

        if (rdx_15 != 0)
            sub_141777b20(*(rsp_1 + 0x1ab8), rdx_15 << 4, 4)

        sub_1422a29e0(rsp_1 + 0x1b88, rsp_1 + 0x338, 0x1748)
        rcx_11 = *(rsp_1 + 0x1ac8)
        *(rsp_1 + 0xb0) = *(rsp_1 + 0x1ad0)
        r14_3 = *(rsp_1 + 0x1ad8)
        r13_1 = -1
    case 0x14171bf9b
        *(rsp_1 + 0x94) = r8
        r9.b = 1
    label_14171c1db:
        *(rsp_1 + 0x20) = r10
        "AWAVAUATVWUS"(nop)
        rdx_2 = *(rsp_1 + 0x1a80)

        if (rdx_2 == 0)
            goto label_14171c210

        goto label_14171c20b
    case 0x14171bfb0
        *(rsp_1 + 0x1c0) = rdx
        *(rsp_1 + 0x1c8) = r10
        *(rsp_1 + 0x1cc) = rbx_1
        *(rsp_1 + 0x1b8) = -1
        *(rsp_1 + 0x20) = 0x48
        "AWAVATVWUS"(nop)
        int64_t r14_1 = *(rsp_1 + 0x1b70)
        void* rsi_1 = *(rsp_1 + 0x1b78)
        int64_t i_6 = *(rsp_1 + 0x1b80)
        void* r12_1 = *(rsp_1 + 0x150)
        sub_1422a29e0(r12_1, rsp_1 + 0x338, 0x1748)
        sub_1422a29e0(r12_1 + 0x1748, rsp_1 + 0x1a90, 0xc0)
        *(r12_1 + 0x1808) = *(rsp_1 + 0x1b50)
        *(r12_1 + 0x1818) = *(rsp_1 + 0x1b60)
        *(r12_1 + 0x1828) = *(rsp_1 + 0x1a80)
        result = *(rsp_1 + 0x1a88)
        *(r12_1 + 0x1830) = result
        *(r12_1 + 0x1820) = 3

        if (i_6 != 0)
            int64_t* rdi_2 = rsi_1 + 0x18
            int64_t i

            do
                int64_t rdx_7 = rdi_2[-1]

                if (rdx_7 != 0)
                    result = sub_141777b20(*rdi_2, rdx_7, 1)

                rdi_2 = &rdi_2[5]
                i = i_6
                i_6 -= 1
            while (i != 1)

        if (r14_1 == 0)
            goto label_14171d7f8

        rdx_8 = r14_1 * 0x28
        r8_3 = 8
        rcx_6 = rsi_1
    label_14171d7f3:
        result = sub_141777b20(rcx_6, rdx_8, r8_3)
    label_14171d7f8:
        *(rsp_1 + 0x32d0)
        *(rsp_1 + 0x32e0)
        *(rsp_1 + 0x32f0)
        *(rsp_1 + 0x3308)
        *(rsp_1 + 0x3310)
        *(rsp_1 + 0x3318)
        *(rsp_1 + 0x3320)
        *(rsp_1 + 0x3328)
        *(rsp_1 + 0x3330)
        *(rsp_1 + 0x3338)
        *(rsp_1 + 0x3340)
        return result
    case 0x14171c0f1
        *(rsp_1 + 0x94) = r8

        if (r9.b == 0)
            goto label_14171c1db

        *(rsp_1 + 0x20) = r10
        "AWAVAUATVWUS"(nop)
        int64_t rax_7 = *(rsp_1 + 0x1a98)

        if (rax_7 != 0)
            sub_141777b20(*(rsp_1 + 0x1aa0), rax_7 * 0x30, 8)

        int64_t rdx_11 = *(rsp_1 + 0x1ab0)

        if (rdx_11 != 0)
            sub_141777b20(*(rsp_1 + 0x1ab8), rdx_11 << 4, 4)

        sub_1422a29e0(rsp_1 + 0x1b88, rsp_1 + 0x338, 0x1748)
        rcx_11 = *(rsp_1 + 0x1ac8)
        *(rsp_1 + 0xb0) = *(rsp_1 + 0x1ad0)
        r14_3 = *(rsp_1 + 0x1ad8)
        r13_1 = *(rsp_1 + 0x1a80)
        *(rsp_1 + 0xf8) = *(rsp_1 + 0x1a88)
        *(rsp_1 + 0x1b0) = *(rsp_1 + 0x1a90)

*(rsp_1 + 0x128) = rcx_11
sub_1422a29e0(rsp_1 + 0x338, rsp_1 + 0x1b88, 0x1748)
*(rsp_1 + 0x1b88) = 0x1e
int64_t r9_3
int512_t zmm0_2
r9_3, zmm0_2 = sub_1405c0c00(&data_1425377b0, rsp_1 + 0x1b88)
*(rsp_1 + 0x1a70) = *(rsp_1 + 0x3370)
*(rsp_1 + 0x156e) = rbx_1
r9_3.b = 1
sub_140ed2250(nop)
sub_140e7f680(rsp_1 + 0xc4, rsp_1 + 0x338)
*(rsp_1 + 0x158) = 0
bool cond:1_1 = *(rsp_1 + 0x3370) u< 0x10
*(rsp_1 + 0x60) = r13_1
char rbp_1
int32_t r13_2

if (cond:1_1)
    if (*(rsp_1 + 0x1a00) != 0)
        sub_1405bcbe1(rsp_1 + 0x19e8, rsp_1 + 0x338)

    int64_t rdx_23 = *(rsp_1 + 0x19f0)
    sub_1404929d0(rsp_1 + 0x1b88, rdx_23, (*(rsp_1 + 0x19f8) << 4) + rdx_23)
    int64_t rdi_4 = *(rsp_1 + 0x1b90)
    *(rsp_1 + 0x28) = *(rsp_1 + 0x1b98)
    *(rsp_1 + 0x20) = rdi_4
    int64_t* rbx_3 = rsp_1 + 0xc4
    "AWAVAUATVWUSH"(nop)
    int64_t rdx_25 = *(rsp_1 + 0x1b88)

    if (rdx_25 != 0)
        sub_141777b20(rdi_4, rdx_25 << 4, 4)

    bool cond:2_1 = *(rsp_1 + 0x1a5c) << 4 s< 0x400
    *(rsp_1 + 0x1b98) = 0x58
    *(rsp_1 + 0x1b9c) = 0xfc
    *(rsp_1 + 0x1ba0) = 0x80
    *(rsp_1 + 0x1ba4) = cond:2_1
    *(rsp_1 + 0x1b88) = 4
    *(rsp_1 + 0x1b90) = 0

    if (*(rsp_1 + 0x110) != 0)
        rbx_3 = rsp_1 + 0x114

    *(rsp_1 + 0x78) = *rbx_3
    *(rsp_1 + 0x80) = rbx_3[1].d
    *(rsp_1 + 0x28) = rsp_1 + 0x1b88
    *(rsp_1 + 0x20) = rdx
    "AWAVAUATVWUSH"(nop)
    *(rsp_1 + 0x148) = r14_3
    rbp_1 = 0
    r13_2 = *(rsp_1 + 0x3370)
    goto label_14171c8d3

*(rsp_1 + 0x1b90) = *(rsp_1 + 0xcc)
*(rsp_1 + 0x1b88) = *(rsp_1 + 0xc4)
sub_140f463c0(nop)
int512_t zmm0_4

if (*(rsp_1 + 0x78) != 1)
    if (*(rsp_1 + 0x1a00) != 0)
        sub_1405bcbe1(rsp_1 + 0x19e8, rsp_1 + 0x338)

    int64_t rdx_28 = *(rsp_1 + 0x19f0)
    sub_1404929d0(rsp_1 + 0x1b88, rdx_28, (*(rsp_1 + 0x19f8) << 4) + rdx_28)
    int64_t rsi_3 = *(rsp_1 + 0x1b90)
    *(rsp_1 + 0x28) = *(rsp_1 + 0x1b98)
    *(rsp_1 + 0x20) = rsi_3
    "AWAVAUATVWUSH"(nop)
    int64_t rdx_30 = *(rsp_1 + 0x1b88)

    if (rdx_30 != 0)
        sub_141777b20(rsi_3, rdx_30 << 4, 4)
else
    zmm0_4.o = *(rsp_1 + 0x78)
    *(rsp_1 + 0x110) = zmm0_4.o

int64_t* rax_27 = rsp_1 + 0x114

if ((*(rsp_1 + 0x110) & 1) == 0)
    rax_27 = rsp_1 + 0xc4

*(rsp_1 + 0xb8) = *rax_27
*(rsp_1 + 0xc0) = rax_27[1].d
int64_t r13_3 = *(rsp_1 + 0x258)
int64_t rbx_5 = r13_3 << 4
int64_t r14_4

if (rbx_5 u> 0x7ffffffffffffffc)
    r14_4 = 0
else
    *(rsp_1 + 0x148) = r14_3
    int64_t* rbp_2 = *(rsp_1 + 0x250)
    int64_t rbx_6
    int64_t* rsi_4

    if (rbx_5 == 0)
        rsi_4 = 4
        rbx_6 = 0

        if (r13_3 == 0)
            goto label_14171c6ab

    label_14171c61e:
        int64_t i_1

        if (r13_3 != 1)
            int32_t* rdx_32 = rsi_4 + 0x1c
            i_1 = 0
            int64_t* r8_17 = rbp_2

            do
                rdx_32[-5] = r8_17[1].d
                *(rdx_32 - 0x1c) = *r8_17
                rdx_32[-4] = 0x3a
                *(rdx_32 - 0xc) = *(r8_17 + 0xc)
                rdx_32[-1] = *(r8_17 + 0x14)
                *rdx_32 = 0x3a
                i_1 += 2
                r8_17 = &r8_17[3]
                rdx_32 = &rdx_32[8]
            while ((r13_3 & 0xfffffffffffffffe) != i_1)

            if ((r13_3.b & 1) == 0)
                goto label_14171c6ab
        else
            i_1 = 0

        int64_t rcx_33 = i_1 * 3
        rsi_4[i_1 * 2 + 1].d = *(rbp_2 + (rcx_33 << 2) + 8)
        rsi_4[i_1 * 2] = *(rbp_2 + (rcx_33 << 2))
        *(&rsi_4[i_1 * 2] + 0xc) = 0x3a
    label_14171c6ab:
        *(rsp_1 + 0x1b90) = *(rsp_1 + 0xc0)
        *(rsp_1 + 0x1b88) = *(rsp_1 + 0xb8)
        *(rsp_1 + 0x30) = r13_3
        *(rsp_1 + 0x28) = rsi_4
        *(rsp_1 + 0x20) = 0
        sub_140f49030(nop)
        rbp_1 = *(rsp_1 + 0x158)
        int512_t zmm0_7

        if ((rbp_1 & 1) != 0)
            *(rsp_1 + 0x1b88) = 4
            *(rsp_1 + 0x1b90) = 0
            *(rsp_1 + 0x1b98) = 0x210000003a
            *(rsp_1 + 0x1ba0) = 0x5d
            *(rsp_1 + 0x1ba4) = 1
            *(rsp_1 + 0x84) = *(rsp_1 + 0xc0)
            *(rsp_1 + 0x7c) = *(rsp_1 + 0xb8)
            *(rsp_1 + 0x78) = 1
            *(rsp_1 + 0x38) = rsp_1 + 0x78
            *(rsp_1 + 0x28) = rsp_1 + 0x1b88
            *(rsp_1 + 0x20) = rdx
            *(rsp_1 + 0x30) = 0
            sub_140f0fd60(nop)

            if (*(rsp_1 + 0x98) != 1)
                *(rsp_1 + 0x1b88) = 4
                *(rsp_1 + 0x1b90) = 0
                *(rsp_1 + 0x1b98) = 0x2100000030
                *(rsp_1 + 0x1ba0) = 0x5d
                *(rsp_1 + 0x1ba4) = 1
                *(rsp_1 + 0x84) = *(rsp_1 + 0xc0)
                *(rsp_1 + 0x7c) = *(rsp_1 + 0xb8)
                *(rsp_1 + 0x78) = 1
                *(rsp_1 + 0x38) = rsp_1 + 0x78
                *(rsp_1 + 0x28) = rsp_1 + 0x1b88
                *(rsp_1 + 0x20) = rdx
                *(rsp_1 + 0x30) = 1
                sub_140f0fd60(nop)
            else
                zmm0_7.o = *(rsp_1 + 0x98)
                *(rsp_1 + 0x40) = zmm0_7.o

        if ((rbp_1 & 1) == 0 || *(rsp_1 + 0x40) != 1)
            *(rsp_1 + 0x1ba4) = 2
            *(rsp_1 + 0x78) = 0
            *(rsp_1 + 0x38) = rsp_1 + 0x78
            *(rsp_1 + 0x28) = rsp_1 + 0x1b88
            *(rsp_1 + 0x20) = rdx
            *(rsp_1 + 0x30) = 0
            sub_140f0fd60(nop)
        else
            zmm0_7.o = *(rsp_1 + 0x40)
            *(rsp_1 + 0x130) = zmm0_7.o

        r13_2 = *(rsp_1 + 0x3370)

        if (rbx_6 != 0)
            sub_141777b20(rsi_4, rbx_6 << 4, 4)

    label_14171c8d3:
        zmm0_7.o = *(rsp_1 + 0x110)
        *(rsp_1 + 0x100) = zmm0_7.o
        int64_t rdi_5 = *(rsp_1 + 0x258)
        rbx_5 = rdi_5 << 4

        if (rbx_5 u<= 0x7ffffffffffffffc)
            int64_t* rsi_5 = *(rsp_1 + 0x250)
            int64_t* rax_37
            int64_t rcx_42

            if (rbx_5 == 0)
                rax_37 = 4
                rcx_42 = 0

                if (rdi_5 == 0)
                    goto label_14171c9e7

            label_14171c95e:
                int64_t i_2

                if (rdi_5 != 1)
                    int32_t* r9_16 = rax_37 + 0x1c
                    i_2 = 0
                    int64_t* r10_1 = rsi_5

                    do
                        r9_16[-5] = r10_1[1].d
                        *(r9_16 - 0x1c) = *r10_1
                        r9_16[-4] = 0x3a
                        *(r9_16 - 0xc) = *(r10_1 + 0xc)
                        r9_16[-1] = *(r10_1 + 0x14)
                        *r9_16 = 0x3a
                        i_2 += 2
                        r10_1 = &r10_1[3]
                        r9_16 = &r9_16[8]
                    while ((rdi_5 & 0xfffffffffffffffe) != i_2)

                    if ((rdi_5.b & 1) == 0)
                        goto label_14171c9e7

                    goto label_14171c9c5

                i_2 = 0
            label_14171c9c5:
                int64_t r8_24 = i_2 * 3
                rax_37[i_2 * 2 + 1].d = *(rsi_5 + (r8_24 << 2) + 8)
                rax_37[i_2 * 2] = *(rsi_5 + (r8_24 << 2))
                *(&rax_37[i_2 * 2] + 0xc) = 0x3a
            label_14171c9e7:
                *(rsp_1 + 0x40) = rcx_42
                *(rsp_1 + 0x48) = rax_37
                *(rsp_1 + 0x50) = rdi_5
                char rbx_9 = *(rsp_1 + 0x100)
                int32_t rax_38 = 0

                if ((rbx_9 & 1) != 0)
                    *(rsp_1 + 0x170) = *(rsp_1 + 0x10c)
                    *(rsp_1 + 0x168) = *(rsp_1 + 0x104)
                    rax_38 = 1

                uint64_t rsi_6 = zx.q(rax_38)

                if (rcx_42 - rdi_5 u< rsi_6)
                    *(rsp_1 + 0x20) = 0x10
                    sub_1409c7770(nop)
                    rdi_5 = *(rsp_1 + 0x50)

                    if (rsi_6 != 0)
                    label_14171ca3b:
                        int64_t* rax_41 = *(rsp_1 + 0x48)
                        rax_41[rdi_5 * 2 + 1].d = *(rsp_1 + 0x170)
                        rax_41[rdi_5 * 2] = *(rsp_1 + 0x168)
                        *(&rax_41[rdi_5 * 2] + 0xc) = 0x38
                        rdi_5 += 1
                else if (rsi_6 != 0)
                    goto label_14171ca3b

                *(rsp_1 + 0x50) = rdi_5
                int32_t rax_42 = 0

                if ((*(rsp_1 + 0x130) & 1) != 0)
                    *(rsp_1 + 0x180) = *(rsp_1 + 0x13c)
                    *(rsp_1 + 0x178) = *(rsp_1 + 0x134)
                    rax_42 = 1

                uint64_t rsi_7 = zx.q(rax_42)

                if (*(rsp_1 + 0x40) - rdi_5 u< rsi_7)
                    *(rsp_1 + 0x20) = 0x10
                    sub_1409c7770(nop)
                    rdi_5 = *(rsp_1 + 0x50)

                    if (rsi_7 != 0)
                    label_14171cab5:
                        int64_t* rax_47 = *(rsp_1 + 0x48)
                        rax_47[rdi_5 * 2 + 1].d = *(rsp_1 + 0x180)
                        rax_47[rdi_5 * 2] = *(rsp_1 + 0x178)
                        *(&rax_47[rdi_5 * 2] + 0xc) = 0x16
                        rdi_5 += 1
                else if (rsi_7 != 0)
                    goto label_14171cab5

                *(rsp_1 + 0x50) = rdi_5
                int64_t rsi_8 = *(rsp_1 + 0x238)
                int64_t r14_6 = *(rsp_1 + 0x240)

                if (r14_6 != 0 && (r14_6 - 1) u/ 5 u>= *(rsp_1 + 0x40) - rdi_5)
                    *(rsp_1 + 0x20) = 0x10
                    sub_1409c7770(nop)
                    rdi_5 = *(rsp_1 + 0x50)

                int64_t rdx_46 = *(rsp_1 + 0x48)
                *(rsp_1 + 0x1b88) = rsi_8
                *(rsp_1 + 0x1b90) = rsi_8 + r14_6 * 0xc
                *(rsp_1 + 0x1b98) = 4
                *(rsp_1 + 0x1ba0) = 1
                *(rsp_1 + 0x78) = rsp_1 + 0x50
                *(rsp_1 + 0x80) = rdi_5
                *(rsp_1 + 0x88) = rdx_46
                sub_1411156f0(rsp_1 + 0x1b88, rsp_1 + 0x78)
                int32_t rax_53 = 0

                if ((rbp_1 & 1) != 0)
                    *(rsp_1 + 0x190) = *(rsp_1 + 0x164)
                    *(rsp_1 + 0x188) = *(rsp_1 + 0x15c)
                    rax_53 = 1

                uint64_t rsi_9 = zx.q(rax_53)
                int64_t rdx_48 = *(rsp_1 + 0x50)

                if (*(rsp_1 + 0x40) - rdx_48 u< rsi_9)
                    *(rsp_1 + 0x20) = 0x10
                    sub_1409c7770(nop)
                    rdx_48 = *(rsp_1 + 0x50)

                    if (rsi_9 != 0)
                    label_14171cbcb:
                        int64_t* rax_58 = *(rsp_1 + 0x48)
                        rax_58[rdx_48 * 2 + 1].d = *(rsp_1 + 0x190)
                        rax_58[rdx_48 * 2] = *(rsp_1 + 0x188)
                        *(&rax_58[rdx_48 * 2] + 0xc) = 0x10
                        rdx_48 += 1
                else if (rsi_9 != 0)
                    goto label_14171cbcb

                *(rsp_1 + 0x50) = rdx_48

                if (r13_2 u<= 0xf)
                    int64_t rax_59 = *(rsp_1 + 0x48)
                    *(rsp_1 + 0x1b88) = rax_59
                    *(rsp_1 + 0x1b90) = (rdx_48 << 4) + rax_59
                    *(rsp_1 + 0x1b98) = rsp_1 + 0x100
                    sub_140492ba0(rsp_1 + 0x78, rsp_1 + 0x1b88)
                    int64_t* r14_7 = rsp_1 + 0xc4

                    if ((rbx_9 & 1) != 0)
                        r14_7 = rsp_1 + 0x104

                    *(rsp_1 + 0xa0) = r14_7[1].d
                    *(rsp_1 + 0x98) = *r14_7
                    int64_t rsi_10 = *(rsp_1 + 0x80)
                    *(rsp_1 + 0x30) = *(rsp_1 + 0x88)
                    *(rsp_1 + 0x28) = rsi_10
                    *(rsp_1 + 0x20) = 0
                    sub_140f49030(nop)
                    int32_t rbx_10 = *(rsp_1 + 0x1b88)
                    int32_t rax_65 = 0

                    if (rbx_10 != 0)
                        *(rsp_1 + 0x1a0) = *(rsp_1 + 0x1b94)
                        *(rsp_1 + 0x198) = *(rsp_1 + 0x1b8c)
                        rax_65 = 1

                    uint64_t rdi_6 = zx.q(rax_65)
                    int64_t rdx_53 = *(rsp_1 + 0x50)
                    int64_t* rax_69

                    if (*(rsp_1 + 0x40) - rdx_53 u< rdi_6)
                        *(rsp_1 + 0x20) = 0x10
                        sub_1409c7770(nop)
                        rdx_53 = *(rsp_1 + 0x50)

                        if (rdi_6 != 0)
                        label_14171cd04:
                            rax_69 = *(rsp_1 + 0x48)
                            rax_69[rdx_53 * 2 + 1].d = *(rsp_1 + 0x1a0)
                            rax_69[rdx_53 * 2] = *(rsp_1 + 0x198)
                            *(&rax_69[rdx_53 * 2] + 0xc) = 0x10
                            rdx_53 += 1
                    else if (rdi_6 != 0)
                        goto label_14171cd04

                    *(rsp_1 + 0x50) = rdx_53
                    rax_69.b = r13_2 != 0xf

                    if ((rax_69.b & rbx_10.b) != 0)
                        *(rsp_1 + 0xa0) = r14_7[1].d
                        *(rsp_1 + 0x98) = *r14_7
                        sub_1415beb20(rsp_1 + 0x338, rsp_1 + 0x98, rdx)

                    int64_t rdx_55 = *(rsp_1 + 0x78)

                    if (rdx_55 != 0)
                        sub_141777b20(rsi_10, rdx_55 << 4, 4)

                *(rsp_1 + 0x1b88) = 0x1f
                sub_1405c0c00(&data_1425377b0, rsp_1 + 0x1b88)
                *(rsp_1 + 0x48)
                *(rsp_1 + 0x20) = *(rsp_1 + 0x50)
                *(rsp_1 + 0x28) = 1
                sub_141150a80(nop)
                "VWSH"(rsp_1 + 0x1b88, rsp_1 + 0x338)
                int64_t r12_2 = *(rsp_1 + 0x1b88)
                int64_t* i_5 = *(rsp_1 + 0x1b90)
                int64_t rbx_11 = *(rsp_1 + 0x1b98)
                int64_t rdi_7 = *(rsp_1 + 0x50)
                int64_t r9_20

                if (rbx_11 u> *(rsp_1 + 0x40) - rdi_7)
                    *(rsp_1 + 0x20) = 0x10
                    sub_1409c7770(nop)
                    r9_20 = *(rsp_1 + 0x48)
                    rdi_7 = *(rsp_1 + 0x50)
                label_14171ce27:
                    int64_t r8_35 = rbx_11 * 0xc
                    uint64_t rdx_63 = zx.q((r8_35 - 0xc) u/ 0xc + 1) & 3
                    int64_t* i_3

                    if (rdx_63.d == 0)
                        i_3 = i_5

                        if (r8_35 - 0xc u>= 0x24)
                        label_14171cead:
                            int32_t* rcx_65 = (rdi_7 << 4) + r9_20 + 0x3c

                            do
                                int64_t rdx_65 = *i_3
                                rcx_65[-0xd] = i_3[1].d
                                *(rcx_65 - 0x3c) = rdx_65
                                rcx_65[-0xc] = 9
                                int64_t rdx_66 = *(i_3 + 0xc)
                                rcx_65[-9] = *(i_3 + 0x14)
                                *(rcx_65 - 0x2c) = rdx_66
                                rcx_65[-8] = 9
                                int64_t rdx_67 = i_3[3]
                                rcx_65[-5] = i_3[4].d
                                *(rcx_65 - 0x1c) = rdx_67
                                rcx_65[-4] = 9
                                int64_t rdx_68 = *(i_3 + 0x24)
                                rcx_65[-1] = *(i_3 + 0x2c)
                                *(rcx_65 - 0xc) = rdx_68
                                *rcx_65 = 9
                                rdi_7 += 4
                                rcx_65 = &rcx_65[0x10]
                                i_3 = &i_3[6]
                            while (i_3 != r8_35 + i_5)
                    else
                        int64_t* r10_4 = (rdi_7 << 4) + r9_20
                        int64_t i_4 = 0
                        i_3 = i_5

                        do
                            int64_t rbx_13 = *i_3
                            int32_t rbp_3 = i_3[1].d
                            i_3 += 0xc
                            r10_4[1].d = rbp_3
                            *r10_4 = rbx_13
                            *(r10_4 + 0xc) = 9
                            i_4 -= 1
                            r10_4 = &r10_4[2]
                        while (neg.q(rdx_63) != i_4)

                        rdi_7 -= i_4

                        if (r8_35 - 0xc u>= 0x24)
                            goto label_14171cead
                else if (rbx_11 != 0)
                    r9_20 = *(rsp_1 + 0x48)
                    goto label_14171ce27

                if (r12_2 != 0)
                    sub_141777b20(i_5, r12_2 * 0xc, 4)

                *(rsp_1 + 0x50) = rdi_7
                *(rsp_1 + 0x250)
                int64_t rax_77 = *(rsp_1 + 0x258)
                int64_t rcx_67 = *(rsp_1 + 0x48)
                *(rsp_1 + 0x30) = rdi_7
                *(rsp_1 + 0x28) = rcx_67
                *(rsp_1 + 0x20) = rax_77
                sub_140eb1340(nop)
                int64_t r12_4 = *(rsp_1 + 0x1b88)
                int64_t r13_6 = *(rsp_1 + 0x1b90)
                int64_t rbp_4 = *(rsp_1 + 0x1b98)
                int64_t rsi_11 = *(rsp_1 + 0x1ba0)
                int64_t rdi_8 = *(rsp_1 + 0x1ba8)
                int64_t rbx_14 = *(rsp_1 + 0x1bb0)
                int64_t r14_8 = *(rsp_1 + 0xa8)

                if (rbp_4 u> *(rsp_1 + 0x98) - r14_8)
                    *(rsp_1 + 0x20) = 0x10
                    sub_1409c7770(nop)
                    r14_8 = *(rsp_1 + 0xa8)
                    sub_1422a29e0((r14_8 << 4) + *(rsp_1 + 0xa0), r13_6, rbp_4 << 4)
                else if (rbp_4 != 0)
                    sub_1422a29e0((r14_8 << 4) + *(rsp_1 + 0xa0), r13_6, rbp_4 << 4)

                *(rsp_1 + 0xa8) = r14_8 + rbp_4

                if (r12_4 != 0)
                    sub_141777b20(r13_6, r12_4 << 4, 4)

                int64_t r12_6 = *(rsp_1 + 0x50)
                int64_t r13_7

                if (rbx_14 u> *(rsp_1 + 0x40) - r12_6)
                    *(rsp_1 + 0x20) = 0x10
                    r13_7 = *(rsp_1 + 0x60)
                    sub_1409c7770(nop)
                    r12_6 = *(rsp_1 + 0x50)
                    sub_1422a29e0((r12_6 << 4) + *(rsp_1 + 0x48), rdi_8, rbx_14 << 4)
                else
                    r13_7 = *(rsp_1 + 0x60)

                    if (rbx_14 != 0)
                        sub_1422a29e0((r12_6 << 4) + *(rsp_1 + 0x48), rdi_8, rbx_14 << 4)

                *(rsp_1 + 0x50) = r12_6 + rbx_14

                if (rsi_11 != 0)
                    sub_141777b20(rdi_8, rsi_11 << 4, 4)
                    *(rsp_1 + 0x50)

                int512_t zmm0_14
                zmm0_14.d = float.s(*(rsp_1 + 0x1a5c) << 4)
                zmm0_14.d = zmm0_14.d f* 0.0009765625f
                *(rsp_1 + 0x48)
                zmm0_14.d = zmm0_14.d f* zmm0_14.d
                zmm0_14.d = zmm0_14.d f* 5f
                int512_t zmm0_15
                zmm0_15.o = __maxss_xmmss_memss(sub_1422a2b28(zmm0_14).d, 0x3f800000)
                int64_t rax_84 = int.q(zmm0_15.d)
                int512_t zmm1
                zmm1.o = zmm0_15.o
                zmm1.d = zmm1.d f- 9.22337204e+18f
                int64_t rdx_77 = (int.q(zmm1.d) & rax_84 s>> 0x3f) | rax_84
                int64_t rax_85 = 0
                zmm1.o = zx.o(0)

                if (zmm0_15.d f>= 0f)
                    rax_85 = rdx_77

                int64_t rcx_79 = -1

                if (zmm0_15.d f<= 1.8446743e+19f)
                    rcx_79 = rax_85

                rbp_4.b = 1
                *(rsp_1 + 0x20) = rcx_79
                *(rsp_1 + 0x30) = 0x20
                *(rsp_1 + 0x28) = 0x4b0
                sub_14119ce50(nop)
                *(rsp_1 + 0x48)
                int64_t rax_86 = *(rsp_1 + 0x50)
                *(rsp_1 + 0x28) = rdx
                *(rsp_1 + 0x20) = rax_86
                *(rsp_1 + 0xb0)
                *(rsp_1 + 0x148)
                sub_140f31190(nop)
                sub_140f31370(rsp_1 + 0x338, rsp_1 + 0x1b8)
                *(rsp_1 + 0x1b88) = 0x20
                sub_1405c0c00(&data_1425377b0, rsp_1 + 0x1b88)
                *(rsp_1 + 0x48)
                *(rsp_1 + 0x50)
                sub_1411ae010(nop)
                *(rsp_1 + 0x1b88) = 0x21
                sub_1405c0c00(&data_1425377b0, rsp_1 + 0x1b88)
                *(rsp_1 + 0x48)
                *(rsp_1 + 0x20) = *(rsp_1 + 0x50)
                sub_140f57ff0(nop)
                int64_t rax_88 = *(rsp_1 + 0x1b88)

                if (rax_88 != 0)
                    sub_141777b20(*(rsp_1 + 0x1b90), rax_88 * 0xc, 4)

                *(rsp_1 + 0x1b88) = 0x22
                sub_1405c0c00(&data_1425377b0, rsp_1 + 0x1b88)
                *(rsp_1 + 0x1b88) = 0x23
                sub_1405c0c00(&data_1425377b0, rsp_1 + 0x1b88)
                int64_t rax_90 = *(rsp_1 + 0x13e8)
                int64_t rcx_86 = *(rsp_1 + 0x13f0)
                *(rsp_1 + 0x1b88) = 0
                *(rsp_1 + 0x1bf8) = 0
                *(rsp_1 + 0x1c68) = rax_90
                *(rsp_1 + 0x1c70) = rax_90 + rcx_86 * 0xc
                "AWAVAUATVWUSH"(rsp_1 + 0x78, rsp_1 + 0x1b88)
                sub_140723610(rsp_1 + 0x338, rsp_1 + 0x78)
                int64_t rdx_90
                rdx_90.b = *(rsp_1 + 0x1a70) u>= 0x17
                sub_1407fd1b0(rsp_1 + 0x338, rdx_90)
                int64_t r9_30
                int512_t zmm0_19
                r9_30, zmm0_19 = "AWAVAUATVWUSH"(rsp_1 + 0x338)
                r9_30.b = 0xff
                int64_t rdx_92
                int512_t zmm0_20
                rdx_92, zmm0_20 = "AWAVATVWSH"(nop)
                int32_t rax_91 = *(rsp_1 + 0x1a70)

                if (rax_91 u>= 0xe)
                    *(rsp_1 + 0x1a5c)
                    *(rsp_1 + 0x1a77)
                    *(rsp_1 + 0x20) = rax_91
                    sub_140e04040(nop)
                    sub_140dda400(rsp_1 + 0x1b88, rsp_1 + 0x338)
                    sub_140ddca40(rsp_1 + 0x1b88, rsp_1 + 0x338)
                    sub_140daa9e0(rsp_1 + 0x1b88)

                if (*(rsp_1 + 0x1698) != 0)
                    int64_t rsi_14 = *(rsp_1 + 0x1688)
                    int64_t rax_94

                    if (rsi_14 == 0)
                        rax_94 = 0
                    else
                        rdx_92.b = 0xff
                        sub_1422a2920(*(rsp_1 + 0x1680), rdx_92, rsi_14 + 0x11)
                        rax_94 = ((rsi_14 + 1) & 0xfffffffffffffff8) - ((rsi_14 + 1) u>> 3)

                        if (rsi_14 u< 8)
                            rax_94 = rsi_14

                    *(rsp_1 + 0x1698) = 0
                    *(rsp_1 + 0x1690) = rax_94

                *(rsp_1 + 0x13f0) = 0
                int32_t rax_95 = *(rsp_1 + 0x1a00)

                if (rax_95 - 2 u>= 2)
                    if (rax_95 != 0)
                        sub_14228de90("internal error: entered unreachable code: invalid Once state/rustc/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/library/std\src\sys\sync\once\futex.rs", 0x79, &data_1426871a8)
                        trap(6)

                    int64_t rdx_96 = *(rsp_1 + 0x19e8)

                    if (rdx_96 != 0)
                        sub_141777b20(*(rsp_1 + 0x19f0), rdx_96 << 4, 4)

                *(rsp_1 + 0x1a00) = 3

                if (*(rsp_1 + 0x1a00) != 0)
                    sub_1405bcbe1(rsp_1 + 0x19e8, rsp_1 + 0x338)

                int64_t rdx_98 = *(rsp_1 + 0x19f0)
                sub_1404929d0(rsp_1 + 0x1b88, rdx_98, (*(rsp_1 + 0x19f8) << 4) + rdx_98)
                int64_t rsi_15 = *(rsp_1 + 0x1b90)
                int64_t rdi_9 = *(rsp_1 + 0x1b98)
                *(rsp_1 + 0x70) = *(rsp_1 + 0xcc)
                *(rsp_1 + 0x68) = *(rsp_1 + 0xc4)
                int512_t zmm0_21
                zmm0_21.o = *(rsp_1 + 0x100)
                *(rsp_1 + 0xd0) = zmm0_21.o
                *(rsp_1 + 0x30) = rdi_9
                *(rsp_1 + 0x28) = rsi_15
                *(rsp_1 + 0x20) = 0
                sub_140f531d0(nop)

                if (*(rsp_1 + 0x3370) u< 0x10)
                    goto label_14171d5cf

                int512_t zmm0_22
                zmm0_22.o = *(rsp_1 + 0x100)
                *(rsp_1 + 0xd0) = zmm0_22.o

                if (*(rsp_1 + 0xd0) != 1)
                label_14171d5b8:
                    rsi_15 = *(rsp_1 + 0x1b90)
                    rdi_9 = *(rsp_1 + 0x1b98)
                label_14171d5cf:
                    *(rsp_1 + 0xd8) = *(rsp_1 + 0x1ac)
                    *(rsp_1 + 0xd0) = *(rsp_1 + 0x1a4)
                    *(rsp_1 + 0x30) = rdi_9
                    *(rsp_1 + 0x28) = rsi_15
                    *(rsp_1 + 0x20) = 0
                    sub_140f471e0(nop)
                else
                    int32_t rdi_10 = *(rsp_1 + 0xd4)
                    int32_t r14_10 = *(rsp_1 + 0xd8)
                    int32_t rbx_15 = *(rsp_1 + 0xdc)
                    *(rsp_1 + 0x68) = rdi_10
                    *(rsp_1 + 0x6c) = r14_10 - 1
                    *(rsp_1 + 0x70) = rbx_15
                    int32_t rax_100
                    rax_100, zmm0_22 = sub_1416fb9e0(rsp_1 + 0x338, rsp_1 + 0x68)

                    if ((rax_100 & 0xffc0) != 0x140)
                        goto label_14171d5b8

                    void* rax_103
                    rax_103, zmm0_22 = sub_1417482f0(zx.q(sub_1416fb9e0(rsp_1 + 0x338, rsp_1 + 0xd4)))

                    if (*(rax_103 + 0x36) != 0)
                        goto label_14171d5b8

                    int32_t rax_104
                    rax_104, zmm0_22 = sub_1416fb9e0(rsp_1 + 0x338, rsp_1 + 0xd4)

                    if ((rax_104.w u>> 6) - 0x35 u< 2)
                        goto label_14171d5b8

                    int32_t rcx_113
                    rcx_113.b = (rax_104 & 0xffc0) == 0x3e00
                    rax_104.b -= 1
                    rax_104.b = rax_104.b u< 0xf
                    rax_104.b &= rcx_113.b

                    if (rax_104.b == 1 && data_1422a4e58 != 0)
                        sub_1405bda60(&data_1422a4e58)

                    if (rax_104.b == 1 && data_1422a4e5c != 0)
                        goto label_14171d5b8

                    *(rsp_1 + 0x68) = rdi_10
                    *(rsp_1 + 0x6c) = r14_10 + 1
                    *(rsp_1 + 0x70) = rbx_15
                    void* rax_107
                    rax_107, zmm0_22 = sub_1417482f0(zx.q(sub_1416fb9e0(rsp_1 + 0x338, rsp_1 + 0x68)))

                    if (*(rax_107 + 0x36) != 0)
                        goto label_14171d5b8

                    *(rsp_1 + 0x70) = *(rsp_1 + 0xdc)
                    *(rsp_1 + 0x68) = *(rsp_1 + 0xd4)
                    sub_140f48560(nop)

                int64_t rdx_105 = *(rsp_1 + 0x1b88)
                int64_t rsi_17 = *(rsp_1 + 0x128)

                if (rdx_105 != 0)
                    sub_141777b20(*(rsp_1 + 0x1b90), rdx_105 << 4, 4)

                if (*(rsp_1 + 0x3370) u> 0xe)
                    *(rsp_1 + 0x1b90) = *(rsp_1 + 0xf4)
                    *(rsp_1 + 0x1b88) = *(rsp_1 + 0xec)
                    sub_1415beb20(rsp_1 + 0x338, rsp_1 + 0x1b88, rdx)

                if (*(rsp_1 + 0x3370) - 0xd u<= 2)
                    sub_140f45730(rsp_1 + 0x338, rsp_1 + 0xec, rdx)

                arg2.d = float.s(*(rsp_1 + 0xec))
                arg1.d = float.s(*(rsp_1 + 0xf0))
                arg3.d = float.s(*(rsp_1 + 0xf4))
                rbp_4.b = r13_7 == -1

                if (r13_7 != -1)
                    *(rsp_1 + 0xf8)
                    *(rsp_1 + 0x1b0)
                    sub_1411b8690(nop)

                    if (r13_7 != 0)
                        sub_141777b20(*(rsp_1 + 0xf8), r13_7, 1)

                *(rsp_1 + 0x1b88) = 0x24
                sub_1405c0c00(&data_1425377b0, rsp_1 + 0x1b88)
                arg2.d = arg2.d f+ 0.5f
                arg3.d = arg3.d f+ 0.5f
                void* rdi_11 = *(rsp_1 + 0x150)
                sub_1422a29e0(rdi_11, rsp_1 + 0x338, 0x1748)
                sub_1422a29e0(rdi_11 + 0x1748, rsp_1 + 0x1b8, 0xc0)
                *(rdi_11 + 0x1808) = *(rsp_1 + 0x98)
                *(rdi_11 + 0x1818) = *(rsp_1 + 0xa8)
                *(rdi_11 + 0x1828) = arg2.d
                *(rdi_11 + 0x182c) = arg1.d
                *(rdi_11 + 0x1830) = arg3.d
                result = *(rsp_1 + 0x94)
                *(rdi_11 + 0x1820) = result
                int64_t rdx_114 = *(rsp_1 + 0x40)

                if (rdx_114 != 0)
                    result = sub_141777b20(*(rsp_1 + 0x48), rdx_114 << 4, 4)

                if (rsi_17 == 0)
                    goto label_14171d7f8

                rdx_8 = rsi_17 * 0xc
                r8_3 = 4
                rcx_6 = *(rsp_1 + 0xb0)
                goto label_14171d7f3

            sub_141777b50()
            r14_4 = 4
            rax_37, zmm0_7 = sub_141777b10(rbx_5, 4)

            if (rax_37 != 0)
                rcx_42 = rdi_5
                r13_2 = *(rsp_1 + 0x3370)

                if (rdi_5 != 0)
                    goto label_14171c95e

                goto label_14171c9e7
        else
            r14_4 = 0
    else
        sub_141777b50()
        r14_4 = 4
        int64_t* rax_29
        rax_29, zmm0_4 = sub_141777b10(rbx_5, 4)

        if (rax_29 != 0)
            rsi_4 = rax_29
            rbx_6 = r13_3

            if (r13_3 != 0)
                goto label_14171c61e

            goto label_14171c6ab

*(rsp_1 + 0x60)
sub_14228106f(r14_4, rbx_5)
trap(6)