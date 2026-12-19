// sub_1416fbb50 @ 0x1416fbb50  (C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe)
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
int64_t* result
int32_t rdx
rax_1, result, rdx = "QPH="()
void* rsp = &var_40 - rax_1
*(rsp + 0x1560) = arg3
*(rsp + 0x1550) = arg2
*(rsp + 0x1540) = arg1
int32_t r13_3 = (rdx * rdx) << 3
int64_t r14_1 = sx.q(r13_3)
*(rsp + 0x1100) = 0
*(rsp + 0x1110) = 0xf0000000
int64_t rsi_2 = r14_1 << 5
rax_1.b = r14_1.d s< 0
bool rcx = rsi_2 u> 0x7ffffffffffffff8 | rax_1.b

if (rcx != 0)
    sub_14228106f(0, rsi_2)
else
    int64_t rax_2

    if (r13_3 == 0)
        rax_2 = 8
    label_1416fbc08:
        *(rsp + 0x1370) = r14_1
        *(rsp + 0x1378) = rax_2
        *(rsp + 0x1380) = 0
        int128_t zmm0_1 = *(rsp + 0x1100)
        *(rsp + 0x8c0) = *(rsp + 0x1110)
        *(rsp + 0x8b0) = zmm0_1
        sub_140447990(rsp + 0x1370, r14_1, rsp + 0x8b0)
        *(rsp + 0x560) = *(rsp + 0x1370)
        *(rsp + 0x570) = *(rsp + 0x1380)
        int64_t* r12_1 = data_14233b210

        if (*r12_1 != 0)
            sub_142247c30()

        int32_t rsi_3 = r12_1[3].d
        int128_t* rax_4
        int32_t rsi_4

        if (rsi_3 == 0)
            rsi_4 = sub_14221cf20(data_14233b210)
            rax_4 = sub_141777b64(zx.q(rsi_4))

            if (rax_4 u<= 1)
                rax_4 = sub_140fb97d0(zx.q(rsi_4), rax_4, 0)
        else
            rsi_4 = rsi_3 - 1
            rax_4 = sub_141777b64(zx.q(rsi_4))

            if (rax_4 u<= 1)
                rax_4 = sub_140fb97d0(zx.q(rsi_4), rax_4, 0)

        if (rax_4 == 0)
            sub_142241140(&data_14237c188)
        else
            *(rsp + 0x638) = 0
            int128_t zmm0_3 = *rax_4
            *rax_4 += 1
            arg1 = data_142684c80
            *(rsp + 0x650) = arg1
            arg2 = data_142684c70
            *(rsp + 0x640) = arg2
            *(rsp + 0x660) = zmm0_3

            if (*r12_1 != 0)
                sub_142247c30()

            int32_t rbp_1 = r12_1[3].d
            int128_t* rax_5
            int32_t rbp_2

            if (rbp_1 == 0)
                rbp_2 = sub_14221cf20(data_14233b210)
                rax_5 = sub_141777b64(zx.q(rbp_2))

                if (rax_5 u<= 1)
                    rax_5 = sub_140fb97d0(zx.q(rbp_2), rax_5, 0)
            else
                rbp_2 = rbp_1 - 1
                rax_5 = sub_141777b64(zx.q(rbp_2))

                if (rax_5 u<= 1)
                    rax_5 = sub_140fb97d0(zx.q(rbp_2), rax_5, 0)

            if (rax_5 == 0)
                sub_142241140(&data_14237c188)
            else
                int128_t zmm0_4 = *rax_5
                *rax_5 += 1
                *(rsp + 0x70) = arg1
                *(rsp + 0x60) = arg2
                *(rsp + 0x80) = zmm0_4

                if (*r12_1 != 0)
                    sub_142247c30()

                int32_t rbp_3 = r12_1[3].d
                int128_t* rax_6
                int32_t rbp_4

                if (rbp_3 == 0)
                    rbp_4 = sub_14221cf20(data_14233b210)
                    rax_6 = sub_141777b64(zx.q(rbp_4))

                    if (rax_6 u<= 1)
                        rax_6 = sub_140fb97d0(zx.q(rbp_4), rax_6, 0)
                else
                    rbp_4 = rbp_3 - 1
                    rax_6 = sub_141777b64(zx.q(rbp_4))

                    if (rax_6 u<= 1)
                        rax_6 = sub_140fb97d0(zx.q(rbp_4), rax_6, 0)

                if (rax_6 == 0)
                    sub_142241140(&data_14237c188)
                else
                    int128_t zmm0_5 = *rax_6
                    *rax_6 += 1
                    *(rsp + 0xa0) = arg1
                    *(rsp + 0x90) = arg2
                    *(rsp + 0xb0) = zmm0_5

                    if (*r12_1 != 0)
                        sub_142247c30()

                    int32_t rbp_5 = r12_1[3].d
                    int128_t* rax_7
                    int32_t rbp_6

                    if (rbp_5 == 0)
                        rbp_6 = sub_14221cf20(data_14233b210)
                        rax_7 = sub_141777b64(zx.q(rbp_6))

                        if (rax_7 u<= 1)
                            rax_7 = sub_140fb97d0(zx.q(rbp_6), rax_7, 0)
                    else
                        rbp_6 = rbp_5 - 1
                        rax_7 = sub_141777b64(zx.q(rbp_6))

                        if (rax_7 u<= 1)
                            rax_7 = sub_140fb97d0(zx.q(rbp_6), rax_7, 0)

                    if (rax_7 == 0)
                        sub_142241140(&data_14237c188)
                    else
                        int128_t zmm0_6 = *rax_7
                        *rax_7 += 1
                        *(rsp + 0xd0) = arg1
                        *(rsp + 0xc0) = arg2
                        *(rsp + 0xe0) = zmm0_6

                        if (*r12_1 != 0)
                            sub_142247c30()

                        int32_t rbp_7 = r12_1[3].d
                        int128_t* rax_8
                        int32_t rbp_8

                        if (rbp_7 == 0)
                            rbp_8 = sub_14221cf20(data_14233b210)
                            rax_8 = sub_141777b64(zx.q(rbp_8))

                            if (rax_8 u<= 1)
                                rax_8 = sub_140fb97d0(zx.q(rbp_8), rax_8, 0)
                        else
                            rbp_8 = rbp_7 - 1
                            rax_8 = sub_141777b64(zx.q(rbp_8))

                            if (rax_8 u<= 1)
                                rax_8 = sub_140fb97d0(zx.q(rbp_8), rax_8, 0)

                        if (rax_8 == 0)
                            sub_142241140(&data_14237c188)
                        else
                            int128_t zmm0_7 = *rax_8
                            *rax_8 += 1
                            *(rsp + 0x100) = arg1
                            *(rsp + 0xf0) = arg2
                            *(rsp + 0x110) = zmm0_7

                            if (*r12_1 != 0)
                                sub_142247c30()

                            int32_t rbp_9 = r12_1[3].d
                            int128_t* rax_9
                            int32_t rbp_10

                            if (rbp_9 == 0)
                                rbp_10 = sub_14221cf20(data_14233b210)
                                rax_9 = sub_141777b64(zx.q(rbp_10))

                                if (rax_9 u<= 1)
                                    rax_9 = sub_140fb97d0(zx.q(rbp_10), rax_9, 0)
                            else
                                rbp_10 = rbp_9 - 1
                                rax_9 = sub_141777b64(zx.q(rbp_10))

                                if (rax_9 u<= 1)
                                    rax_9 = sub_140fb97d0(zx.q(rbp_10), rax_9, 0)

                            if (rax_9 == 0)
                                sub_142241140(&data_14237c188)
                            else
                                int128_t zmm0_8 = *rax_9
                                *rax_9 += 1
                                *(rsp + 0x130) = arg1
                                *(rsp + 0x120) = arg2
                                *(rsp + 0x140) = zmm0_8

                                if (*r12_1 != 0)
                                    sub_142247c30()

                                int32_t rbp_11 = r12_1[3].d
                                int128_t* rax_10
                                int32_t rbp_12

                                if (rbp_11 == 0)
                                    rbp_12 = sub_14221cf20(data_14233b210)
                                    rax_10 = sub_141777b64(zx.q(rbp_12))

                                    if (rax_10 u<= 1)
                                        rax_10 = sub_140fb97d0(zx.q(rbp_12), rax_10, 0)
                                else
                                    rbp_12 = rbp_11 - 1
                                    rax_10 = sub_141777b64(zx.q(rbp_12))

                                    if (rax_10 u<= 1)
                                        rax_10 = sub_140fb97d0(zx.q(rbp_12), rax_10, 0)

                                if (rax_10 == 0)
                                    sub_142241140(&data_14237c188)
                                else
                                    int128_t zmm0_9 = *rax_10
                                    *rax_10 += 1
                                    *(rsp + 0x160) = arg1
                                    *(rsp + 0x150) = arg2
                                    *(rsp + 0x170) = zmm0_9

                                    if (*r12_1 != 0)
                                        sub_142247c30()

                                    int32_t rbp_13 = r12_1[3].d
                                    int128_t* rax_11
                                    int32_t rbp_14

                                    if (rbp_13 == 0)
                                        rbp_14 = sub_14221cf20(data_14233b210)
                                        rax_11 = sub_141777b64(zx.q(rbp_14))

                                        if (rax_11 u<= 1)
                                            rax_11 = sub_140fb97d0(zx.q(rbp_14), rax_11, 0)
                                    else
                                        rbp_14 = rbp_13 - 1
                                        rax_11 = sub_141777b64(zx.q(rbp_14))

                                        if (rax_11 u<= 1)
                                            rax_11 = sub_140fb97d0(zx.q(rbp_14), rax_11, 0)

                                    if (rax_11 == 0)
                                        sub_142241140(&data_14237c188)
                                    else
                                        int128_t zmm0_10 = *rax_11
                                        *rax_11 += 1
                                        *(rsp + 0x190) = arg1
                                        *(rsp + 0x180) = arg2
                                        *(rsp + 0x1a0) = zmm0_10

                                        if (*r12_1 != 0)
                                            sub_142247c30()

                                        int32_t rbp_15 = r12_1[3].d
                                        int128_t* rax_12
                                        int32_t rbp_16

                                        if (rbp_15 == 0)
                                            rbp_16 = sub_14221cf20(data_14233b210)
                                            rax_12 = sub_141777b64(zx.q(rbp_16))

                                            if (rax_12 u<= 1)
                                                rax_12 = sub_140fb97d0(zx.q(rbp_16), rax_12, 0)
                                        else
                                            rbp_16 = rbp_15 - 1
                                            rax_12 = sub_141777b64(zx.q(rbp_16))

                                            if (rax_12 u<= 1)
                                                rax_12 = sub_140fb97d0(zx.q(rbp_16), rax_12, 0)

                                        if (rax_12 == 0)
                                            sub_142241140(&data_14237c188)
                                        else
                                            int128_t zmm0_11 = *rax_12
                                            *rax_12 += 1
                                            *(rsp + 0x1c0) = arg1
                                            *(rsp + 0x1b0) = arg2
                                            *(rsp + 0x1d0) = zmm0_11

                                            if (*r12_1 != 0)
                                                sub_142247c30()

                                            int32_t rbp_17 = r12_1[3].d
                                            int128_t* rax_13
                                            int32_t rbp_18

                                            if (rbp_17 == 0)
                                                rbp_18 = sub_14221cf20(data_14233b210)
                                                rax_13 = sub_141777b64(zx.q(rbp_18))

                                                if (rax_13 u<= 1)
                                                    rax_13 = sub_140fb97d0(zx.q(rbp_18), rax_13, 0)
                                            else
                                                rbp_18 = rbp_17 - 1
                                                rax_13 = sub_141777b64(zx.q(rbp_18))

                                                if (rax_13 u<= 1)
                                                    rax_13 = sub_140fb97d0(zx.q(rbp_18), rax_13, 0)

                                            if (rax_13 == 0)
                                                sub_142241140(&data_14237c188)
                                            else
                                                int128_t zmm0_12 = *rax_13
                                                *rax_13 += 1
                                                *(rsp + 0x1f0) = arg1
                                                *(rsp + 0x1e0) = arg2
                                                *(rsp + 0x200) = zmm0_12

                                                if (*r12_1 != 0)
                                                    sub_142247c30()

                                                int32_t rbp_19 = r12_1[3].d
                                                int128_t* rax_14
                                                int32_t rbp_20

                                                if (rbp_19 == 0)
                                                    rbp_20 = sub_14221cf20(data_14233b210)
                                                    rax_14 = sub_141777b64(zx.q(rbp_20))

                                                    if (rax_14 u<= 1)
                                                        rax_14 = sub_140fb97d0(zx.q(rbp_20), rax_14, 0)
                                                else
                                                    rbp_20 = rbp_19 - 1
                                                    rax_14 = sub_141777b64(zx.q(rbp_20))

                                                    if (rax_14 u<= 1)
                                                        rax_14 = sub_140fb97d0(zx.q(rbp_20), rax_14, 0)

                                                if (rax_14 == 0)
                                                    sub_142241140(&data_14237c188)
                                                else
                                                    int128_t zmm0_13 = *rax_14
                                                    *rax_14 += 1
                                                    *(rsp + 0x220) = arg1
                                                    *(rsp + 0x210) = arg2
                                                    *(rsp + 0x230) = zmm0_13

                                                    if (*r12_1 != 0)
                                                        sub_142247c30()

                                                    int32_t rbp_21 = r12_1[3].d
                                                    int128_t* rax_15
                                                    int32_t rbp_22

                                                    if (rbp_21 == 0)
                                                        rbp_22 = sub_14221cf20(data_14233b210)
                                                        rax_15 = sub_141777b64(zx.q(rbp_22))

                                                        if (rax_15 u<= 1)
                                                            rax_15 = sub_140fb97d0(zx.q(rbp_22), rax_15, 0)
                                                    else
                                                        rbp_22 = rbp_21 - 1
                                                        rax_15 = sub_141777b64(zx.q(rbp_22))

                                                        if (rax_15 u<= 1)
                                                            rax_15 = sub_140fb97d0(zx.q(rbp_22), rax_15, 0)

                                                    if (rax_15 == 0)
                                                        sub_142241140(&data_14237c188)
                                                    else
                                                        int128_t zmm0_14 = *rax_15
                                                        *rax_15 += 1
                                                        *(rsp + 0x250) = arg1
                                                        *(rsp + 0x240) = arg2
                                                        *(rsp + 0x260) = zmm0_14

                                                        if (*r12_1 != 0)
                                                            sub_142247c30()

                                                        int32_t rbp_23 = r12_1[3].d
                                                        int128_t* rax_16
                                                        int32_t rbp_24

                                                        if (rbp_23 == 0)
                                                            rbp_24 = sub_14221cf20(data_14233b210)
                                                            rax_16 = sub_141777b64(zx.q(rbp_24))

                                                            if (rax_16 u<= 1)
                                                                rax_16 = sub_140fb97d0(zx.q(rbp_24), rax_16, 0)
                                                        else
                                                            rbp_24 = rbp_23 - 1
                                                            rax_16 = sub_141777b64(zx.q(rbp_24))

                                                            if (rax_16 u<= 1)
                                                                rax_16 = sub_140fb97d0(zx.q(rbp_24), rax_16, 0)

                                                        if (rax_16 == 0)
                                                            sub_142241140(&data_14237c188)
                                                        else
                                                            int128_t zmm0_15 = *rax_16
                                                            *rax_16 += 1
                                                            *(rsp + 0x280) = arg1
                                                            *(rsp + 0x270) = arg2
                                                            *(rsp + 0x290) = zmm0_15

                                                            if (*r12_1 != 0)
                                                                sub_142247c30()

                                                            int32_t rbp_25 = r12_1[3].d
                                                            int128_t* rax_17
                                                            int32_t rbp_26

                                                            if (rbp_25 == 0)
                                                                rbp_26 = sub_14221cf20(data_14233b210)
                                                                rax_17 = sub_141777b64(zx.q(rbp_26))

                                                                if (rax_17 u<= 1)
                                                                    rax_17 = sub_140fb97d0(zx.q(rbp_26), rax_17, 0)
                                                            else
                                                                rbp_26 = rbp_25 - 1
                                                                rax_17 = sub_141777b64(zx.q(rbp_26))

                                                                if (rax_17 u<= 1)
                                                                    rax_17 = sub_140fb97d0(zx.q(rbp_26), rax_17, 0)

                                                            if (rax_17 == 0)
                                                                sub_142241140(&data_14237c188)
                                                            else
                                                                int128_t zmm0_16 = *rax_17
                                                                *rax_17 += 1
                                                                *(rsp + 0x2b0) = arg1
                                                                *(rsp + 0x2a0) = arg2
                                                                *(rsp + 0x2c0) = zmm0_16

                                                                if (*r12_1 != 0)
                                                                    sub_142247c30()

                                                                int32_t rbp_27 = r12_1[3].d
                                                                int128_t* rax_18
                                                                int32_t rbp_28

                                                                if (rbp_27 == 0)
                                                                    rbp_28 = sub_14221cf20(data_14233b210)
                                                                    rax_18 = sub_141777b64(zx.q(rbp_28))

                                                                    if (rax_18 u<= 1)
                                                                        rax_18 = sub_140fb97d0(zx.q(rbp_28), rax_18, 0)
                                                                else
                                                                    rbp_28 = rbp_27 - 1
                                                                    rax_18 = sub_141777b64(zx.q(rbp_28))

                                                                    if (rax_18 u<= 1)
                                                                        rax_18 = sub_140fb97d0(zx.q(rbp_28), rax_18, 0)

                                                                if (rax_18 == 0)
                                                                    sub_142241140(&data_14237c188)
                                                                else
                                                                    int128_t zmm0_17 = *rax_18
                                                                    *rax_18 += 1
                                                                    *(rsp + 0x2e0) = arg1
                                                                    *(rsp + 0x2d0) = arg2
                                                                    *(rsp + 0x2f0) = zmm0_17

                                                                    if (*r12_1 != 0)
                                                                        sub_142247c30()

                                                                    int32_t rbp_29 = r12_1[3].d
                                                                    int128_t* rax_19
                                                                    int32_t rbp_30

                                                                    if (rbp_29 == 0)
                                                                        rbp_30 = sub_14221cf20(data_14233b210)
                                                                        rax_19 = sub_141777b64(zx.q(rbp_30))

                                                                        if (rax_19 u<= 1)
                                                                            rax_19 = sub_140fb97d0(zx.q(rbp_30), rax_19, 0)
                                                                    else
                                                                        rbp_30 = rbp_29 - 1
                                                                        rax_19 = sub_141777b64(zx.q(rbp_30))

                                                                        if (rax_19 u<= 1)
                                                                            rax_19 = sub_140fb97d0(zx.q(rbp_30), rax_19, 0)

                                                                    if (rax_19 == 0)
                                                                        sub_142241140(&data_14237c188)
                                                                    else
                                                                        int128_t zmm0_18 = *rax_19
                                                                        *rax_19 += 1
                                                                        *(rsp + 0x460) = arg1
                                                                        *(rsp + 0x450) = arg2
                                                                        *(rsp + 0x470) = zmm0_18

                                                                        if (*r12_1 != 0)
                                                                            sub_142247c30()

                                                                        int32_t rbp_31 = r12_1[3].d
                                                                        int128_t* rax_20
                                                                        int32_t rbp_32

                                                                        if (rbp_31 == 0)
                                                                            rbp_32 = sub_14221cf20(data_14233b210)
                                                                            rax_20 = sub_141777b64(zx.q(rbp_32))

                                                                            if (rax_20 u<= 1)
                                                                                rax_20 = sub_140fb97d0(zx.q(rbp_32), rax_20, 0)
                                                                        else
                                                                            rbp_32 = rbp_31 - 1
                                                                            rax_20 = sub_141777b64(zx.q(rbp_32))

                                                                            if (rax_20 u<= 1)
                                                                                rax_20 = sub_140fb97d0(zx.q(rbp_32), rax_20, 0)

                                                                        if (rax_20 == 0)
                                                                            sub_142241140(&data_14237c188)
                                                                        else
                                                                            int128_t zmm0_19 = *rax_20
                                                                            *rax_20 += 1
                                                                            *(rsp + 0x310) = arg1
                                                                            *(rsp + 0x300) = arg2
                                                                            *(rsp + 0x320) = zmm0_19

                                                                            if (*r12_1 != 0)
                                                                                sub_142247c30()

                                                                            int32_t rbp_33 = r12_1[3].d
                                                                            int128_t* rax_21
                                                                            int32_t rbp_34

                                                                            if (rbp_33 == 0)
                                                                                rbp_34 = sub_14221cf20(data_14233b210)
                                                                                rax_21 = sub_141777b64(zx.q(rbp_34))

                                                                                if (rax_21 u<= 1)
                                                                                    rax_21 = sub_140fb97d0(zx.q(rbp_34), rax_21, 0)
                                                                            else
                                                                                rbp_34 = rbp_33 - 1
                                                                                rax_21 = sub_141777b64(zx.q(rbp_34))

                                                                                if (rax_21 u<= 1)
                                                                                    rax_21 = sub_140fb97d0(zx.q(rbp_34), rax_21, 0)

                                                                            if (rax_21 == 0)
                                                                                sub_142241140(&data_14237c188)
                                                                            else
                                                                                int128_t zmm0_20 = *rax_21
                                                                                *rax_21 += 1
                                                                                *(rsp + 0x340) = arg1
                                                                                *(rsp + 0x330) = arg2
                                                                                *(rsp + 0x350) = zmm0_20

                                                                                if (*r12_1 != 0)
                                                                                    sub_142247c30()

                                                                                int32_t rbp_35 = r12_1[3].d
                                                                                int128_t* rax_22
                                                                                int32_t rbp_36

                                                                                if (rbp_35 == 0)
                                                                                    rbp_36 = sub_14221cf20(data_14233b210)
                                                                                    rax_22 = sub_141777b64(zx.q(rbp_36))

                                                                                    if (rax_22 u<= 1)
                                                                                        rax_22 = sub_140fb97d0(zx.q(rbp_36), rax_22, 0)
                                                                                else
                                                                                    rbp_36 = rbp_35 - 1
                                                                                    rax_22 = sub_141777b64(zx.q(rbp_36))

                                                                                    if (rax_22 u<= 1)
                                                                                        rax_22 = sub_140fb97d0(zx.q(rbp_36), rax_22, 0)

                                                                                if (rax_22 == 0)
                                                                                    sub_142241140(&data_14237c188)
                                                                                else
                                                                                    int128_t zmm0_21 = *rax_22
                                                                                    *rax_22 += 1
                                                                                    *(rsp + 0x370) = arg1
                                                                                    *(rsp + 0x360) = arg2
                                                                                    *(rsp + 0x380) = zmm0_21

                                                                                    if (*r12_1 != 0)
                                                                                        sub_142247c30()

                                                                                    int32_t rbp_37 = r12_1[3].d
                                                                                    int128_t* rax_23
                                                                                    int32_t rbp_38

                                                                                    if (rbp_37 == 0)
                                                                                        rbp_38 = sub_14221cf20(data_14233b210)
                                                                                        rax_23 = sub_141777b64(zx.q(rbp_38))

                                                                                        if (rax_23 u<= 1)
                                                                                            rax_23 = sub_140fb97d0(zx.q(rbp_38), rax_23, 0)
                                                                                    else
                                                                                        rbp_38 = rbp_37 - 1
                                                                                        rax_23 = sub_141777b64(zx.q(rbp_38))

                                                                                        if (rax_23 u<= 1)
                                                                                            rax_23 = sub_140fb97d0(zx.q(rbp_38), rax_23, 0)

                                                                                    if (rax_23 == 0)
                                                                                        sub_142241140(&data_14237c188)
                                                                                    else
                                                                                        int128_t zmm0_22 = *rax_23
                                                                                        *rax_23 += 1
                                                                                        *(rsp + 0x3a0) = arg1
                                                                                        *(rsp + 0x390) = arg2
                                                                                        *(rsp + 0x3b0) = zmm0_22

                                                                                        if (*r12_1 != 0)
                                                                                            sub_142247c30()

                                                                                        int32_t rbp_39 = r12_1[3].d
                                                                                        int128_t* rax_24
                                                                                        int32_t rbp_40

                                                                                        if (rbp_39 == 0)
                                                                                            rbp_40 = sub_14221cf20(data_14233b210)
                                                                                            rax_24 = sub_141777b64(zx.q(rbp_40))

                                                                                            if (rax_24 u<= 1)
                                                                                                rax_24 = sub_140fb97d0(zx.q(rbp_40), rax_24, 0)
                                                                                        else
                                                                                            rbp_40 = rbp_39 - 1
                                                                                            rax_24 = sub_141777b64(zx.q(rbp_40))

                                                                                            if (rax_24 u<= 1)
                                                                                                rax_24 = sub_140fb97d0(zx.q(rbp_40), rax_24, 0)

                                                                                        if (rax_24 == 0)
                                                                                            sub_142241140(&data_14237c188)
                                                                                        else
                                                                                            int128_t zmm0_23 = *rax_24
                                                                                            *rax_24 += 1
                                                                                            *(rsp + 0x3d0) = arg1
                                                                                            *(rsp + 0x3c0) = arg2
                                                                                            *(rsp + 0x3e0) = zmm0_23

                                                                                            if (*r12_1 != 0)
                                                                                                sub_142247c30()

                                                                                            int32_t rbp_41 = r12_1[3].d
                                                                                            int128_t* rax_25
                                                                                            int32_t rbp_42

                                                                                            if (rbp_41 == 0)
                                                                                                rbp_42 = sub_14221cf20(data_14233b210)
                                                                                                rax_25 = sub_141777b64(zx.q(rbp_42))

                                                                                                if (rax_25 u<= 1)
                                                                                                    rax_25 = sub_140fb97d0(zx.q(rbp_42), rax_25, 0)
                                                                                            else
                                                                                                rbp_42 = rbp_41 - 1
                                                                                                rax_25 = sub_141777b64(zx.q(rbp_42))

                                                                                                if (rax_25 u<= 1)
                                                                                                    rax_25 = sub_140fb97d0(zx.q(rbp_42), rax_25, 0)

                                                                                            if (rax_25 == 0)
                                                                                                sub_142241140(&data_14237c188)
                                                                                            else
                                                                                                int128_t zmm0_24 = *rax_25
                                                                                                *rax_25 += 1
                                                                                                *(rsp + 0x400) = arg1
                                                                                                *(rsp + 0x3f0) = arg2
                                                                                                *(rsp + 0x410) = zmm0_24

                                                                                                if (*r12_1 != 0)
                                                                                                    sub_142247c30()

                                                                                                int32_t rbp_43 = r12_1[3].d
                                                                                                int128_t* rax_26
                                                                                                int32_t rbp_44

                                                                                                if (rbp_43 == 0)
                                                                                                    rbp_44 = sub_14221cf20(data_14233b210)
                                                                                                    rax_26 = sub_141777b64(zx.q(rbp_44))

                                                                                                    if (rax_26 u<= 1)
                                                                                                        rax_26 = sub_140fb97d0(zx.q(rbp_44), rax_26, 0)
                                                                                                else
                                                                                                    rbp_44 = rbp_43 - 1
                                                                                                    rax_26 = sub_141777b64(zx.q(rbp_44))

                                                                                                    if (rax_26 u<= 1)
                                                                                                        rax_26 = sub_140fb97d0(zx.q(rbp_44), rax_26, 0)

                                                                                                if (rax_26 == 0)
                                                                                                    sub_142241140(&data_14237c188)
                                                                                                else
                                                                                                    int128_t zmm0_25 = *rax_26
                                                                                                    *rax_26 += 1
                                                                                                    *(rsp + 0x430) = arg1
                                                                                                    *(rsp + 0x420) = arg2
                                                                                                    *(rsp + 0x440) = zmm0_25

                                                                                                    if (*r12_1 != 0)
                                                                                                        sub_142247c30()

                                                                                                    int32_t rbp_45 = r12_1[3].d
                                                                                                    int128_t* rax_27
                                                                                                    int32_t rbp_46

                                                                                                    if (rbp_45 == 0)
                                                                                                        rbp_46 = sub_14221cf20(data_14233b210)
                                                                                                        rax_27 = sub_141777b64(zx.q(rbp_46))

                                                                                                        if (rax_27 u<= 1)
                                                                                                            rax_27 = sub_140fb97d0(zx.q(rbp_46), rax_27, 0)
                                                                                                    else
                                                                                                        rbp_46 = rbp_45 - 1
                                                                                                        rax_27 = sub_141777b64(zx.q(rbp_46))

                                                                                                        if (rax_27 u<= 1)
                                                                                                            rax_27 = sub_140fb97d0(zx.q(rbp_46), rax_27, 0)

                                                                                                    if (rax_27 == 0)
                                                                                                        sub_142241140(&data_14237c188)
                                                                                                    else
                                                                                                        int128_t zmm0_26 = *rax_27
                                                                                                        *rax_27 += 1
                                                                                                        *(rsp + 0x40) = arg1
                                                                                                        *(rsp + 0x30) = arg2
                                                                                                        *(rsp + 0x50) = zmm0_26

                                                                                                        if (*r12_1 != 0)
                                                                                                            sub_142247c30()

                                                                                                        int32_t rbp_47 = r12_1[3].d
                                                                                                        int128_t* rax_28
                                                                                                        int32_t rbp_48

                                                                                                        if (rbp_47 == 0)
                                                                                                            rbp_48 = sub_14221cf20(data_14233b210)
                                                                                                            rax_28 = sub_141777b64(zx.q(rbp_48))

                                                                                                            if (rax_28 u<= 1)
                                                                                                                rax_28 = sub_140fb97d0(zx.q(rbp_48), rax_28, 0)
                                                                                                        else
                                                                                                            rbp_48 = rbp_47 - 1
                                                                                                            rax_28 = sub_141777b64(zx.q(rbp_48))

                                                                                                            if (rax_28 u<= 1)
                                                                                                                rax_28 = sub_140fb97d0(zx.q(rbp_48), rax_28, 0)

                                                                                                        if (rax_28 == 0)
                                                                                                            sub_142241140(&data_14237c188)
                                                                                                        else
                                                                                                            int128_t zmm0_27 = *rax_28
                                                                                                            *rax_28 += 1
                                                                                                            *(rsp + 0x520) = arg1
                                                                                                            *(rsp + 0x510) = arg2
                                                                                                            *(rsp + 0x530) = zmm0_27

                                                                                                            if (*r12_1 != 0)
                                                                                                                sub_142247c30()

                                                                                                            int32_t rbp_49 = r12_1[3].d
                                                                                                            int128_t* rax_29
                                                                                                            int32_t rbp_50

                                                                                                            if (rbp_49 == 0)
                                                                                                                rbp_50 = sub_14221cf20(data_14233b210)
                                                                                                                rax_29 = sub_141777b64(zx.q(rbp_50))

                                                                                                                if (rax_29 u<= 1)
                                                                                                                    rax_29 = sub_140fb97d0(zx.q(rbp_50), rax_29, 0)
                                                                                                            else
                                                                                                                rbp_50 = rbp_49 - 1
                                                                                                                rax_29 = sub_141777b64(zx.q(rbp_50))

                                                                                                                if (rax_29 u<= 1)
                                                                                                                    rax_29 = sub_140fb97d0(zx.q(rbp_50), rax_29, 0)

                                                                                                            if (rax_29 == 0)
                                                                                                                sub_142241140(&data_14237c188)
                                                                                                            else
                                                                                                                int128_t zmm0_28 = *rax_29
                                                                                                                *rax_29 += 1
                                                                                                                *(rsp + 0x5d0) = arg1
                                                                                                                *(rsp + 0x5c0) = arg2
                                                                                                                *(rsp + 0x5e0) = zmm0_28

                                                                                                                if (*r12_1 != 0)
                                                                                                                    sub_142247c30()

                                                                                                                int32_t rbp_51 = r12_1[3].d
                                                                                                                int128_t* rax_30
                                                                                                                int32_t rbp_52

                                                                                                                if (rbp_51 == 0)
                                                                                                                    rbp_52 = sub_14221cf20(data_14233b210)
                                                                                                                    rax_30 = sub_141777b64(zx.q(rbp_52))

                                                                                                                    if (rax_30 u<= 1)
                                                                                                                        rax_30 = sub_140fb97d0(zx.q(rbp_52), rax_30, 0)
                                                                                                                else
                                                                                                                    rbp_52 = rbp_51 - 1
                                                                                                                    rax_30 = sub_141777b64(zx.q(rbp_52))

                                                                                                                    if (rax_30 u<= 1)
                                                                                                                        rax_30 = sub_140fb97d0(zx.q(rbp_52), rax_30, 0)

                                                                                                                if (rax_30 == 0)
                                                                                                                    sub_142241140(&data_14237c188)
                                                                                                                else
                                                                                                                    int128_t zmm0_29 = *rax_30
                                                                                                                    *rax_30 += 1
                                                                                                                    *(rsp + 0x680) = arg1
                                                                                                                    *(rsp + 0x670) = arg2
                                                                                                                    *(rsp + 0x690) = zmm0_29

                                                                                                                    if (*r12_1 != 0)
                                                                                                                        sub_142247c30()

                                                                                                                    int32_t rbp_53 = r12_1[3].d
                                                                                                                    int128_t* rax_31
                                                                                                                    int32_t rbp_54

                                                                                                                    if (rbp_53 == 0)
                                                                                                                        rbp_54 = sub_14221cf20(data_14233b210)
                                                                                                                        rax_31 = sub_141777b64(zx.q(rbp_54))

                                                                                                                        if (rax_31 u<= 1)
                                                                                                                            rax_31 = sub_140fb97d0(zx.q(rbp_54), rax_31, 0)
                                                                                                                    else
                                                                                                                        rbp_54 = rbp_53 - 1
                                                                                                                        rax_31 = sub_141777b64(zx.q(rbp_54))

                                                                                                                        if (rax_31 u<= 1)
                                                                                                                            rax_31 = sub_140fb97d0(zx.q(rbp_54), rax_31, 0)

                                                                                                                    if (rax_31 == 0)
                                                                                                                        sub_142241140(&data_14237c188)
                                                                                                                    else
                                                                                                                        int128_t zmm0_30 = *rax_31
                                                                                                                        *rax_31 += 1
                                                                                                                        *(rsp + 0x720) = arg1
                                                                                                                        *(rsp + 0x710) = arg2
                                                                                                                        *(rsp + 0x730) = zmm0_30

                                                                                                                        if (*r12_1 != 0)
                                                                                                                            sub_142247c30()

                                                                                                                        int32_t rbp_55 = r12_1[3].d
                                                                                                                        int128_t* rax_32
                                                                                                                        int32_t rbp_56

                                                                                                                        if (rbp_55 == 0)
                                                                                                                            rbp_56 = sub_14221cf20(data_14233b210)
                                                                                                                            rax_32 = sub_141777b64(zx.q(rbp_56))

                                                                                                                            if (rax_32 u<= 1)
                                                                                                                                rax_32 = sub_140fb97d0(zx.q(rbp_56), rax_32, 0)
                                                                                                                        else
                                                                                                                            rbp_56 = rbp_55 - 1
                                                                                                                            rax_32 = sub_141777b64(zx.q(rbp_56))

                                                                                                                            if (rax_32 u<= 1)
                                                                                                                                rax_32 = sub_140fb97d0(zx.q(rbp_56), rax_32, 0)

                                                                                                                        if (rax_32 == 0)
                                                                                                                            sub_142241140(&data_14237c188)
                                                                                                                        else
                                                                                                                            int128_t zmm0_31 = *rax_32
                                                                                                                            *rax_32 += 1
                                                                                                                            *(rsp + 0x1050) = arg1
                                                                                                                            *(rsp + 0x1040) = arg2
                                                                                                                            *(rsp + 0x1060) = zmm0_31

                                                                                                                            if (*r12_1 != 0)
                                                                                                                                sub_142247c30()

                                                                                                                            int32_t rbp_57 = r12_1[3].d
                                                                                                                            int128_t* rax_33
                                                                                                                            int32_t rbp_58

                                                                                                                            if (rbp_57 == 0)
                                                                                                                                rbp_58 = sub_14221cf20(data_14233b210)
                                                                                                                                rax_33 = sub_141777b64(zx.q(rbp_58))

                                                                                                                                if (rax_33 u<= 1)
                                                                                                                                    rax_33 = sub_140fb97d0(zx.q(rbp_58), rax_33, 0)
                                                                                                                            else
                                                                                                                                rbp_58 = rbp_57 - 1
                                                                                                                                rax_33 = sub_141777b64(zx.q(rbp_58))

                                                                                                                                if (rax_33 u<= 1)
                                                                                                                                    rax_33 = sub_140fb97d0(zx.q(rbp_58), rax_33, 0)

                                                                                                                            if (rax_33 == 0)
                                                                                                                                sub_142241140(&data_14237c188)
                                                                                                                            else
                                                                                                                                int128_t zmm0_32 = *rax_33
                                                                                                                                *rax_33 += 1
                                                                                                                                *(rsp + 0xf40) = arg1
                                                                                                                                *(rsp + 0xf30) = arg2
                                                                                                                                *(rsp + 0xf50) = zmm0_32

                                                                                                                                if (*r12_1 != 0)
                                                                                                                                    sub_142247c30()

                                                                                                                                int32_t rbp_59 = r12_1[3].d
                                                                                                                                int128_t* rax_34
                                                                                                                                int32_t rbp_60

                                                                                                                                if (rbp_59 == 0)
                                                                                                                                    rbp_60 = sub_14221cf20(data_14233b210)
                                                                                                                                    rax_34 = sub_141777b64(zx.q(rbp_60))

                                                                                                                                    if (rax_34 u<= 1)
                                                                                                                                        rax_34 = sub_140fb97d0(zx.q(rbp_60), rax_34, 0)
                                                                                                                                else
                                                                                                                                    rbp_60 = rbp_59 - 1
                                                                                                                                    rax_34 = sub_141777b64(zx.q(rbp_60))

                                                                                                                                    if (rax_34 u<= 1)
                                                                                                                                        rax_34 = sub_140fb97d0(zx.q(rbp_60), rax_34, 0)

                                                                                                                                if (rax_34 == 0)
                                                                                                                                    sub_142241140(&data_14237c188)
                                                                                                                                else
                                                                                                                                    int128_t zmm0_33 = *rax_34
                                                                                                                                    *rax_34 += 1
                                                                                                                                    *(rsp + 0x1380) = arg1
                                                                                                                                    *(rsp + 0x1370) = arg2
                                                                                                                                    *(rsp + 0x1390) = zmm0_33

                                                                                                                                    if (*r12_1 != 0)
                                                                                                                                        sub_142247c30()

                                                                                                                                    int32_t rbp_61 = r12_1[3].d
                                                                                                                                    int128_t* rax_35
                                                                                                                                    int32_t rbp_62

                                                                                                                                    if (rbp_61 == 0)
                                                                                                                                        rbp_62 = sub_14221cf20(data_14233b210)
                                                                                                                                        rax_35 = sub_141777b64(zx.q(rbp_62))

                                                                                                                                        if (rax_35 u<= 1)
                                                                                                                                            rax_35 = sub_140fb97d0(zx.q(rbp_62), rax_35, 0)
                                                                                                                                    else
                                                                                                                                        rbp_62 = rbp_61 - 1
                                                                                                                                        rax_35 = sub_141777b64(zx.q(rbp_62))

                                                                                                                                        if (rax_35 u<= 1)
                                                                                                                                            rax_35 = sub_140fb97d0(zx.q(rbp_62), rax_35, 0)

                                                                                                                                    if (rax_35 == 0)
                                                                                                                                        sub_142241140(&data_14237c188)
                                                                                                                                    else
                                                                                                                                        int128_t zmm0_34 = *rax_35
                                                                                                                                        *rax_35 += 1
                                                                                                                                        *(rsp + 0x1110) = arg1
                                                                                                                                        *(rsp + 0x1100) = arg2
                                                                                                                                        *(rsp + 0x1120) = zmm0_34

                                                                                                                                        if (*r12_1 != 0)
                                                                                                                                            sub_142247c30()

                                                                                                                                        int32_t rbp_63 = r12_1[3].d
                                                                                                                                        int128_t* rax_36
                                                                                                                                        int32_t rbp_64

                                                                                                                                        if (rbp_63 == 0)
                                                                                                                                            rbp_64 = sub_14221cf20(data_14233b210)
                                                                                                                                            rax_36 = sub_141777b64(zx.q(rbp_64))

                                                                                                                                            if (rax_36 u<= 1)
                                                                                                                                                rax_36 = sub_140fb97d0(zx.q(rbp_64), rax_36, 0)
                                                                                                                                        else
                                                                                                                                            rbp_64 = rbp_63 - 1
                                                                                                                                            rax_36 = sub_141777b64(zx.q(rbp_64))

                                                                                                                                            if (rax_36 u<= 1)
                                                                                                                                                rax_36 = sub_140fb97d0(zx.q(rbp_64), rax_36, 0)

                                                                                                                                        if (rax_36 == 0)
                                                                                                                                            sub_142241140(&data_14237c188)
                                                                                                                                        else
                                                                                                                                            int128_t zmm0_35 = *rax_36
                                                                                                                                            *rax_36 += 1
                                                                                                                                            int128_t zmm1 = *(rsp + 0x60)
                                                                                                                                            int128_t zmm2 = *(rsp + 0x70)
                                                                                                                                            *(rsp + 0x918) = *(rsp + 0x80)
                                                                                                                                            *(rsp + 0x908) = zmm2
                                                                                                                                            *(rsp + 0x8f8) = zmm1
                                                                                                                                            zmm2 = *(rsp + 0xa0)
                                                                                                                                            int128_t zmm3 = *(rsp + 0xb0)
                                                                                                                                            *(rsp + 0x928) = *(rsp + 0x90)
                                                                                                                                            *(rsp + 0x938) = zmm2
                                                                                                                                            *(rsp + 0x948) = zmm3
                                                                                                                                            zmm2 = *(rsp + 0xd0)
                                                                                                                                            zmm3 = *(rsp + 0xe0)
                                                                                                                                            *(rsp + 0x958) = *(rsp + 0xc0)
                                                                                                                                            *(rsp + 0x968) = zmm2
                                                                                                                                            *(rsp + 0x978) = zmm3
                                                                                                                                            zmm1 = *(rsp + 0xf0)
                                                                                                                                            zmm2 = *(rsp + 0x100)
                                                                                                                                            *(rsp + 0x9a8) = *(rsp + 0x110)
                                                                                                                                            *(rsp + 0x998) = zmm2
                                                                                                                                            *(rsp + 0x988) = zmm1
                                                                                                                                            zmm2 = *(rsp + 0x130)
                                                                                                                                            zmm3 = *(rsp + 0x140)
                                                                                                                                            *(rsp + 0x9b8) = *(rsp + 0x120)
                                                                                                                                            *(rsp + 0x9c8) = zmm2
                                                                                                                                            *(rsp + 0x9d8) = zmm3
                                                                                                                                            zmm2 = *(rsp + 0x160)
                                                                                                                                            zmm3 = *(rsp + 0x170)
                                                                                                                                            *(rsp + 0x9e8) = *(rsp + 0x150)
                                                                                                                                            *(rsp + 0x9f8) = zmm2
                                                                                                                                            *(rsp + 0xa08) = zmm3
                                                                                                                                            __builtin_memset(rsp + 0xef8, 0, 0x1c)
                                                                                                                                            *(rsp + 0x8f4) = 0xff
                                                                                                                                            zmm2 = *(rsp + 0x180)
                                                                                                                                            zmm3 = *(rsp + 0x190)
                                                                                                                                            *(rsp + 0xa38) = *(rsp + 0x1a0)
                                                                                                                                            *(rsp + 0xa28) = zmm3
                                                                                                                                            *(rsp + 0xa18) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x1b0)
                                                                                                                                            zmm3 = *(rsp + 0x1c0)
                                                                                                                                            *(rsp + 0xa68) = *(rsp + 0x1d0)
                                                                                                                                            *(rsp + 0xa58) = zmm3
                                                                                                                                            *(rsp + 0xa48) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x1e0)
                                                                                                                                            zmm3 = *(rsp + 0x1f0)
                                                                                                                                            *(rsp + 0xa98) = *(rsp + 0x200)
                                                                                                                                            *(rsp + 0xa88) = zmm3
                                                                                                                                            *(rsp + 0xa78) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x210)
                                                                                                                                            zmm3 = *(rsp + 0x220)
                                                                                                                                            *(rsp + 0xac8) = *(rsp + 0x230)
                                                                                                                                            *(rsp + 0xab8) = zmm3
                                                                                                                                            *(rsp + 0xaa8) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x240)
                                                                                                                                            zmm3 = *(rsp + 0x250)
                                                                                                                                            *(rsp + 0xaf8) = *(rsp + 0x260)
                                                                                                                                            *(rsp + 0xae8) = zmm3
                                                                                                                                            *(rsp + 0xad8) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x270)
                                                                                                                                            zmm3 = *(rsp + 0x280)
                                                                                                                                            *(rsp + 0xb28) = *(rsp + 0x290)
                                                                                                                                            *(rsp + 0xb18) = zmm3
                                                                                                                                            *(rsp + 0xb08) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x2a0)
                                                                                                                                            zmm3 = *(rsp + 0x2b0)
                                                                                                                                            *(rsp + 0xb58) = *(rsp + 0x2c0)
                                                                                                                                            *(rsp + 0xb48) = zmm3
                                                                                                                                            *(rsp + 0xb38) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x2d0)
                                                                                                                                            zmm3 = *(rsp + 0x2e0)
                                                                                                                                            *(rsp + 0xb88) = *(rsp + 0x2f0)
                                                                                                                                            *(rsp + 0xb78) = zmm3
                                                                                                                                            *(rsp + 0xb68) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x450)
                                                                                                                                            zmm3 = *(rsp + 0x460)
                                                                                                                                            *(rsp + 0xbb8) = *(rsp + 0x470)
                                                                                                                                            *(rsp + 0xba8) = zmm3
                                                                                                                                            *(rsp + 0xb98) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x300)
                                                                                                                                            zmm3 = *(rsp + 0x310)
                                                                                                                                            *(rsp + 0xbe8) = *(rsp + 0x320)
                                                                                                                                            *(rsp + 0xbd8) = zmm3
                                                                                                                                            *(rsp + 0xbc8) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x330)
                                                                                                                                            zmm3 = *(rsp + 0x340)
                                                                                                                                            *(rsp + 0xc18) = *(rsp + 0x350)
                                                                                                                                            *(rsp + 0xc08) = zmm3
                                                                                                                                            *(rsp + 0xbf8) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x360)
                                                                                                                                            zmm3 = *(rsp + 0x370)
                                                                                                                                            *(rsp + 0xc48) = *(rsp + 0x380)
                                                                                                                                            *(rsp + 0xc38) = zmm3
                                                                                                                                            *(rsp + 0xc28) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x390)
                                                                                                                                            zmm3 = *(rsp + 0x3a0)
                                                                                                                                            *(rsp + 0xc78) = *(rsp + 0x3b0)
                                                                                                                                            *(rsp + 0xc68) = zmm3
                                                                                                                                            *(rsp + 0xc58) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x3c0)
                                                                                                                                            zmm3 = *(rsp + 0x3d0)
                                                                                                                                            *(rsp + 0xca8) = *(rsp + 0x3e0)
                                                                                                                                            *(rsp + 0xc98) = zmm3
                                                                                                                                            *(rsp + 0xc88) = zmm2
                                                                                                                                            *(rsp + 0x8b0) = 0
                                                                                                                                            *(rsp + 0x8b8) = 8
                                                                                                                                            *(rsp + 0x8c0) = 0
                                                                                                                                            *(rsp + 0xf14) = 0
                                                                                                                                            zmm2 = *(rsp + 0x3f0)
                                                                                                                                            zmm3 = *(rsp + 0x400)
                                                                                                                                            *(rsp + 0xcd8) = *(rsp + 0x410)
                                                                                                                                            *(rsp + 0xcc8) = zmm3
                                                                                                                                            *(rsp + 0xcb8) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x420)
                                                                                                                                            zmm3 = *(rsp + 0x430)
                                                                                                                                            *(rsp + 0xd08) = *(rsp + 0x440)
                                                                                                                                            *(rsp + 0xcf8) = zmm3
                                                                                                                                            *(rsp + 0xce8) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x30)
                                                                                                                                            zmm3 = *(rsp + 0x40)
                                                                                                                                            *(rsp + 0xd38) = *(rsp + 0x50)
                                                                                                                                            *(rsp + 0xd28) = zmm3
                                                                                                                                            *(rsp + 0xd18) = zmm2
                                                                                                                                            *(rsp + 0xf20) = 0
                                                                                                                                            zmm2 = *(rsp + 0x510)
                                                                                                                                            zmm3 = *(rsp + 0x520)
                                                                                                                                            *(rsp + 0xd68) = *(rsp + 0x530)
                                                                                                                                            *(rsp + 0xd58) = zmm3
                                                                                                                                            *(rsp + 0xd48) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x5c0)
                                                                                                                                            zmm3 = *(rsp + 0x5d0)
                                                                                                                                            *(rsp + 0xd98) = *(rsp + 0x5e0)
                                                                                                                                            *(rsp + 0xd88) = zmm3
                                                                                                                                            *(rsp + 0xd78) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x670)
                                                                                                                                            zmm3 = *(rsp + 0x680)
                                                                                                                                            *(rsp + 0xdc8) = *(rsp + 0x690)
                                                                                                                                            *(rsp + 0xdb8) = zmm3
                                                                                                                                            *(rsp + 0xda8) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x710)
                                                                                                                                            zmm3 = *(rsp + 0x720)
                                                                                                                                            *(rsp + 0xdf8) = *(rsp + 0x730)
                                                                                                                                            *(rsp + 0xde8) = zmm3
                                                                                                                                            *(rsp + 0xdd8) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0x1040)
                                                                                                                                            zmm3 = *(rsp + 0x1050)
                                                                                                                                            *(rsp + 0xe28) = *(rsp + 0x1060)
                                                                                                                                            *(rsp + 0xe18) = zmm3
                                                                                                                                            *(rsp + 0xe08) = zmm2
                                                                                                                                            zmm2 = *(rsp + 0xf30)
                                                                                                                                            zmm3 = *(rsp + 0xf40)
                                                                                                                                            *(rsp + 0xe58) = *(rsp + 0xf50)
                                                                                                                                            *(rsp + 0xe48) = zmm3
                                                                                                                                            *(rsp + 0xe38) = zmm2
                                                                                                                                            *(rsp + 0x8c8) = 0
                                                                                                                                            *(rsp + 0x8d0) = 4
                                                                                                                                            *(rsp + 0x8d8) = zx.o(0)
                                                                                                                                            *(rsp + 0xf24) = 0
                                                                                                                                            *(rsp + 0xf18) = 0
                                                                                                                                            zmm1 = *(rsp + 0x1370)
                                                                                                                                            zmm2 = *(rsp + 0x1380)
                                                                                                                                            *(rsp + 0xe88) = *(rsp + 0x1390)
                                                                                                                                            *(rsp + 0xe78) = zmm2
                                                                                                                                            *(rsp + 0xe68) = zmm1
                                                                                                                                            zmm1 = *(rsp + 0x1100)
                                                                                                                                            zmm2 = *(rsp + 0x1110)
                                                                                                                                            *(rsp + 0xeb8) = *(rsp + 0x1120)
                                                                                                                                            *(rsp + 0xea8) = zmm2
                                                                                                                                            *(rsp + 0xe98) = zmm1
                                                                                                                                            *(rsp + 0xed8) = arg1
                                                                                                                                            *(rsp + 0xec8) = arg2
                                                                                                                                            *(rsp + 0xee8) = zmm0_35

                                                                                                                                            if (*r12_1 != 0)
                                                                                                                                                sub_142247c30()

                                                                                                                                            int32_t rbp_65 = r12_1[3].d
                                                                                                                                            int128_t* rax_37
                                                                                                                                            int32_t rbp_66

                                                                                                                                            if (rbp_65 == 0)
                                                                                                                                                rbp_66 = sub_14221cf20(data_14233b210)
                                                                                                                                                rax_37 = sub_141777b64(zx.q(rbp_66))

                                                                                                                                                if (rax_37 u<= 1)
                                                                                                                                                    rax_37 = sub_140fb97d0(zx.q(rbp_66), rax_37, 0)
                                                                                                                                            else
                                                                                                                                                rbp_66 = rbp_65 - 1
                                                                                                                                                rax_37 = sub_141777b64(zx.q(rbp_66))

                                                                                                                                                if (rax_37 u<= 1)
                                                                                                                                                    rax_37 = sub_140fb97d0(zx.q(rbp_66), rax_37, 0)

                                                                                                                                            if (rax_37 == 0)
                                                                                                                                                sub_142241140(&data_14237c188)
                                                                                                                                            else
                                                                                                                                                int128_t zmm0_36 = *rax_37
                                                                                                                                                *rax_37 += 1
                                                                                                                                                *(rsp + 0x7c0) = arg1
                                                                                                                                                *(rsp + 0x7b0) = arg2
                                                                                                                                                *(rsp + 0x7d0) = zmm0_36

                                                                                                                                                if (*r12_1 != 0)
                                                                                                                                                    sub_142247c30()

                                                                                                                                                int32_t rbp_67 = r12_1[3].d
                                                                                                                                                int128_t* rax_38
                                                                                                                                                int32_t rbp_68

                                                                                                                                                if (rbp_67 == 0)
                                                                                                                                                    rbp_68 = sub_14221cf20(data_14233b210)
                                                                                                                                                    rax_38 = sub_141777b64(zx.q(rbp_68))

                                                                                                                                                    if (rax_38 u<= 1)
                                                                                                                                                        rax_38 = sub_140fb97d0(zx.q(rbp_68), rax_38, 0)
                                                                                                                                                else
                                                                                                                                                    rbp_68 = rbp_67 - 1
                                                                                                                                                    rax_38 = sub_141777b64(zx.q(rbp_68))

                                                                                                                                                    if (rax_38 u<= 1)
                                                                                                                                                        rax_38 = sub_140fb97d0(zx.q(rbp_68), rax_38, 0)

                                                                                                                                                if (rax_38 == 0)
                                                                                                                                                    sub_142241140(&data_14237c188)
                                                                                                                                                else
                                                                                                                                                    int128_t zmm0_37 = *rax_38
                                                                                                                                                    *rax_38 += 1
                                                                                                                                                    *(rsp + 0x7f0) = arg1
                                                                                                                                                    *(rsp + 0x7e0) = arg2
                                                                                                                                                    *(rsp + 0x800) = zmm0_37

                                                                                                                                                    if (*r12_1 != 0)
                                                                                                                                                        sub_142247c30()

                                                                                                                                                    int32_t rbp_69 = r12_1[3].d
                                                                                                                                                    int128_t* rax_39
                                                                                                                                                    int32_t rbp_70

                                                                                                                                                    if (rbp_69 == 0)
                                                                                                                                                        rbp_70 = sub_14221cf20(data_14233b210)
                                                                                                                                                        rax_39 = sub_141777b64(zx.q(rbp_70))

                                                                                                                                                        if (rax_39 u<= 1)
                                                                                                                                                            rax_39 = sub_140fb97d0(zx.q(rbp_70), rax_39, 0)
                                                                                                                                                    else
                                                                                                                                                        rbp_70 = rbp_69 - 1
                                                                                                                                                        rax_39 = sub_141777b64(zx.q(rbp_70))

                                                                                                                                                        if (rax_39 u<= 1)
                                                                                                                                                            rax_39 = sub_140fb97d0(zx.q(rbp_70), rax_39, 0)

                                                                                                                                                    if (rax_39 == 0)
                                                                                                                                                        sub_142241140(&data_14237c188)
                                                                                                                                                    else
                                                                                                                                                        int128_t zmm0_38 = *rax_39
                                                                                                                                                        *rax_39 += 1
                                                                                                                                                        *(rsp + 0x70) = arg1
                                                                                                                                                        *(rsp + 0x60) = arg2
                                                                                                                                                        *(rsp + 0x80) = zmm0_38

                                                                                                                                                        if (*r12_1 != 0)
                                                                                                                                                            sub_142247c30()

                                                                                                                                                        int32_t rbp_71 = r12_1[3].d
                                                                                                                                                        int128_t* rax_40
                                                                                                                                                        int32_t rbp_72

                                                                                                                                                        if (rbp_71 == 0)
                                                                                                                                                            rbp_72 = sub_14221cf20(data_14233b210)
                                                                                                                                                            rax_40 = sub_141777b64(zx.q(rbp_72))

                                                                                                                                                            if (rax_40 u<= 1)
                                                                                                                                                                rax_40 = sub_140fb97d0(zx.q(rbp_72), rax_40, 0)
                                                                                                                                                        else
                                                                                                                                                            rbp_72 = rbp_71 - 1
                                                                                                                                                            rax_40 = sub_141777b64(zx.q(rbp_72))

                                                                                                                                                            if (rax_40 u<= 1)
                                                                                                                                                                rax_40 = sub_140fb97d0(zx.q(rbp_72), rax_40, 0)

                                                                                                                                                        if (rax_40 == 0)
                                                                                                                                                            sub_142241140(&data_14237c188)
                                                                                                                                                        else
                                                                                                                                                            int128_t zmm0_39 = *rax_40
                                                                                                                                                            *rax_40 += 1
                                                                                                                                                            *(rsp + 0xa0) = arg1
                                                                                                                                                            *(rsp + 0x90) = arg2
                                                                                                                                                            *(rsp + 0xb0) = zmm0_39

                                                                                                                                                            if (*r12_1 != 0)
                                                                                                                                                                sub_142247c30()

                                                                                                                                                            int32_t rbp_73 = r12_1[3].d
                                                                                                                                                            int128_t* rax_41
                                                                                                                                                            int32_t rbp_74

                                                                                                                                                            if (rbp_73 == 0)
                                                                                                                                                                rbp_74 = sub_14221cf20(data_14233b210)
                                                                                                                                                                rax_41 = sub_141777b64(zx.q(rbp_74))

                                                                                                                                                                if (rax_41 u<= 1)
                                                                                                                                                                    rax_41 = sub_140fb97d0(zx.q(rbp_74), rax_41, 0)
                                                                                                                                                            else
                                                                                                                                                                rbp_74 = rbp_73 - 1
                                                                                                                                                                rax_41 = sub_141777b64(zx.q(rbp_74))

                                                                                                                                                                if (rax_41 u<= 1)
                                                                                                                                                                    rax_41 = sub_140fb97d0(zx.q(rbp_74), rax_41, 0)

                                                                                                                                                            if (rax_41 == 0)
                                                                                                                                                                sub_142241140(&data_14237c188)
                                                                                                                                                            else
                                                                                                                                                                int128_t zmm0_40 = *rax_41
                                                                                                                                                                *rax_41 += 1
                                                                                                                                                                *(rsp + 0xd0) = arg1
                                                                                                                                                                *(rsp + 0xc0) = arg2
                                                                                                                                                                *(rsp + 0xe0) = zmm0_40

                                                                                                                                                                if (*r12_1 != 0)
                                                                                                                                                                    sub_142247c30()

                                                                                                                                                                int32_t rbp_75 = r12_1[3].d
                                                                                                                                                                int128_t* rax_42
                                                                                                                                                                int32_t rbp_76

                                                                                                                                                                if (rbp_75 == 0)
                                                                                                                                                                    rbp_76 = sub_14221cf20(data_14233b210)
                                                                                                                                                                    rax_42 = sub_141777b64(zx.q(rbp_76))

                                                                                                                                                                    if (rax_42 u<= 1)
                                                                                                                                                                        rax_42 = sub_140fb97d0(zx.q(rbp_76), rax_42, 0)
                                                                                                                                                                else
                                                                                                                                                                    rbp_76 = rbp_75 - 1
                                                                                                                                                                    rax_42 = sub_141777b64(zx.q(rbp_76))

                                                                                                                                                                    if (rax_42 u<= 1)
                                                                                                                                                                        rax_42 = sub_140fb97d0(zx.q(rbp_76), rax_42, 0)

                                                                                                                                                                if (rax_42 == 0)
                                                                                                                                                                    sub_142241140(&data_14237c188)
                                                                                                                                                                else
                                                                                                                                                                    int128_t zmm0_41 = *rax_42
                                                                                                                                                                    *rax_42 += 1
                                                                                                                                                                    *(rsp + 0x100) = arg1
                                                                                                                                                                    *(rsp + 0xf0) = arg2
                                                                                                                                                                    *(rsp + 0x110) = zmm0_41
                                                                                                                                                                    *(rsp + 0x1370) = 2
                                                                                                                                                                    *(rsp + 0x1040) = -1
                                                                                                                                                                    *(rsp + 0x590) = *(rsp + 0x570)
                                                                                                                                                                    *(rsp + 0x580) = *(rsp + 0x560)

                                                                                                                                                                    if (*r12_1 != 0)
                                                                                                                                                                        sub_142247c30()

                                                                                                                                                                    int32_t rbp_77 = r12_1[3].d
                                                                                                                                                                    int128_t* rax_44
                                                                                                                                                                    int32_t rbp_78

                                                                                                                                                                    if (rbp_77 == 0)
                                                                                                                                                                        rbp_78 = sub_14221cf20(data_14233b210)
                                                                                                                                                                        rax_44 = sub_141777b64(zx.q(rbp_78))

                                                                                                                                                                        if (rax_44 u<= 1)
                                                                                                                                                                            rax_44 = sub_140fb97d0(zx.q(rbp_78), rax_44, 0)
                                                                                                                                                                    else
                                                                                                                                                                        rbp_78 = rbp_77 - 1
                                                                                                                                                                        rax_44 = sub_141777b64(zx.q(rbp_78))

                                                                                                                                                                        if (rax_44 u<= 1)
                                                                                                                                                                            rax_44 = sub_140fb97d0(zx.q(rbp_78), rax_44, 0)

                                                                                                                                                                    if (rax_44 == 0)
                                                                                                                                                                        sub_142241140(&data_14237c188)
                                                                                                                                                                    else
                                                                                                                                                                        int128_t zmm0_42 = *rax_44
                                                                                                                                                                        *rax_44 += 1
                                                                                                                                                                        *(rsp + 0x130) = arg1
                                                                                                                                                                        *(rsp + 0x120) = arg2
                                                                                                                                                                        *(rsp + 0x140) = zmm0_42

                                                                                                                                                                        if (*r12_1 != 0)
                                                                                                                                                                            sub_142247c30()

                                                                                                                                                                        int32_t rbp_79 = r12_1[3].d
                                                                                                                                                                        int128_t* rax_45
                                                                                                                                                                        int32_t rbp_80

                                                                                                                                                                        if (rbp_79 == 0)
                                                                                                                                                                            rbp_80 = sub_14221cf20(data_14233b210)
                                                                                                                                                                            rax_45 = sub_141777b64(zx.q(rbp_80))

                                                                                                                                                                            if (rax_45 u<= 1)
                                                                                                                                                                                rax_45 = sub_140fb97d0(zx.q(rbp_80), rax_45, 0)
                                                                                                                                                                        else
                                                                                                                                                                            rbp_80 = rbp_79 - 1
                                                                                                                                                                            rax_45 = sub_141777b64(zx.q(rbp_80))

                                                                                                                                                                            if (rax_45 u<= 1)
                                                                                                                                                                                rax_45 = sub_140fb97d0(zx.q(rbp_80), rax_45, 0)

                                                                                                                                                                        if (rax_45 == 0)
                                                                                                                                                                            sub_142241140(&data_14237c188)
                                                                                                                                                                        else
                                                                                                                                                                            int128_t zmm0_43 = *rax_45
                                                                                                                                                                            *rax_45 += 1
                                                                                                                                                                            *(rsp + 0x160) = arg1
                                                                                                                                                                            *(rsp + 0x150) = arg2
                                                                                                                                                                            *(rsp + 0x170) = zmm0_43

                                                                                                                                                                            if (*r12_1 != 0)
                                                                                                                                                                                sub_142247c30()

                                                                                                                                                                            int32_t rbp_81 = r12_1[3].d
                                                                                                                                                                            int128_t* rax_46
                                                                                                                                                                            int32_t rbp_82

                                                                                                                                                                            if (rbp_81 == 0)
                                                                                                                                                                                rbp_82 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                rax_46 = sub_141777b64(zx.q(rbp_82))

                                                                                                                                                                                if (rax_46 u<= 1)
                                                                                                                                                                                    rax_46 = sub_140fb97d0(zx.q(rbp_82), rax_46, 0)
                                                                                                                                                                            else
                                                                                                                                                                                rbp_82 = rbp_81 - 1
                                                                                                                                                                                rax_46 = sub_141777b64(zx.q(rbp_82))

                                                                                                                                                                                if (rax_46 u<= 1)
                                                                                                                                                                                    rax_46 = sub_140fb97d0(zx.q(rbp_82), rax_46, 0)

                                                                                                                                                                            if (rax_46 == 0)
                                                                                                                                                                                sub_142241140(&data_14237c188)
                                                                                                                                                                            else
                                                                                                                                                                                int128_t zmm0_44 = *rax_46
                                                                                                                                                                                *rax_46 += 1
                                                                                                                                                                                *(rsp + 0x190) = arg1
                                                                                                                                                                                *(rsp + 0x180) = arg2
                                                                                                                                                                                *(rsp + 0x1a0) = zmm0_44

                                                                                                                                                                                if (*r12_1 != 0)
                                                                                                                                                                                    sub_142247c30()

                                                                                                                                                                                int32_t rbp_83 = r12_1[3].d
                                                                                                                                                                                int128_t* rax_47
                                                                                                                                                                                int32_t rbp_84

                                                                                                                                                                                if (rbp_83 == 0)
                                                                                                                                                                                    rbp_84 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                    rax_47 = sub_141777b64(zx.q(rbp_84))

                                                                                                                                                                                    if (rax_47 u<= 1)
                                                                                                                                                                                        rax_47 = sub_140fb97d0(zx.q(rbp_84), rax_47, 0)
                                                                                                                                                                                else
                                                                                                                                                                                    rbp_84 = rbp_83 - 1
                                                                                                                                                                                    rax_47 = sub_141777b64(zx.q(rbp_84))

                                                                                                                                                                                    if (rax_47 u<= 1)
                                                                                                                                                                                        rax_47 = sub_140fb97d0(zx.q(rbp_84), rax_47, 0)

                                                                                                                                                                                if (rax_47 == 0)
                                                                                                                                                                                    sub_142241140(&data_14237c188)
                                                                                                                                                                                else
                                                                                                                                                                                    int128_t zmm0_45 = *rax_47
                                                                                                                                                                                    *rax_47 += 1
                                                                                                                                                                                    *(rsp + 0x1c0) = arg1
                                                                                                                                                                                    *(rsp + 0x1b0) = arg2
                                                                                                                                                                                    *(rsp + 0x1d0) = zmm0_45

                                                                                                                                                                                    if (*r12_1 != 0)
                                                                                                                                                                                        sub_142247c30()

                                                                                                                                                                                    int32_t rbp_85 = r12_1[3].d
                                                                                                                                                                                    int128_t* rax_48
                                                                                                                                                                                    int32_t rbp_86

                                                                                                                                                                                    if (rbp_85 == 0)
                                                                                                                                                                                        rbp_86 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                        rax_48 = sub_141777b64(zx.q(rbp_86))

                                                                                                                                                                                        if (rax_48 u<= 1)
                                                                                                                                                                                            rax_48 = sub_140fb97d0(zx.q(rbp_86), rax_48, 0)
                                                                                                                                                                                    else
                                                                                                                                                                                        rbp_86 = rbp_85 - 1
                                                                                                                                                                                        rax_48 = sub_141777b64(zx.q(rbp_86))

                                                                                                                                                                                        if (rax_48 u<= 1)
                                                                                                                                                                                            rax_48 = sub_140fb97d0(zx.q(rbp_86), rax_48, 0)

                                                                                                                                                                                    if (rax_48 == 0)
                                                                                                                                                                                        sub_142241140(&data_14237c188)
                                                                                                                                                                                    else
                                                                                                                                                                                        int128_t zmm0_46 = *rax_48
                                                                                                                                                                                        *rax_48 += 1
                                                                                                                                                                                        *(rsp + 0x1f0) = arg1
                                                                                                                                                                                        *(rsp + 0x1e0) = arg2
                                                                                                                                                                                        *(rsp + 0x200) = zmm0_46

                                                                                                                                                                                        if (*r12_1 != 0)
                                                                                                                                                                                            sub_142247c30()

                                                                                                                                                                                        int32_t rbp_87 = r12_1[3].d
                                                                                                                                                                                        int128_t* rax_49
                                                                                                                                                                                        int32_t rbp_88

                                                                                                                                                                                        if (rbp_87 == 0)
                                                                                                                                                                                            rbp_88 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                            rax_49 = sub_141777b64(zx.q(rbp_88))

                                                                                                                                                                                            if (rax_49 u<= 1)
                                                                                                                                                                                                rax_49 = sub_140fb97d0(zx.q(rbp_88), rax_49, 0)
                                                                                                                                                                                        else
                                                                                                                                                                                            rbp_88 = rbp_87 - 1
                                                                                                                                                                                            rax_49 = sub_141777b64(zx.q(rbp_88))

                                                                                                                                                                                            if (rax_49 u<= 1)
                                                                                                                                                                                                rax_49 = sub_140fb97d0(zx.q(rbp_88), rax_49, 0)

                                                                                                                                                                                        if (rax_49 == 0)
                                                                                                                                                                                            sub_142241140(&data_14237c188)
                                                                                                                                                                                        else
                                                                                                                                                                                            int128_t zmm0_47 = *rax_49
                                                                                                                                                                                            *rax_49 += 1
                                                                                                                                                                                            *(rsp + 0x220) = arg1
                                                                                                                                                                                            *(rsp + 0x210) = arg2
                                                                                                                                                                                            *(rsp + 0x230) = zmm0_47

                                                                                                                                                                                            if (*r12_1 != 0)
                                                                                                                                                                                                sub_142247c30()

                                                                                                                                                                                            int32_t rbp_89 = r12_1[3].d
                                                                                                                                                                                            int128_t* rax_50
                                                                                                                                                                                            int32_t rbp_90

                                                                                                                                                                                            if (rbp_89 == 0)
                                                                                                                                                                                                rbp_90 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                rax_50 = sub_141777b64(zx.q(rbp_90))

                                                                                                                                                                                                if (rax_50 u<= 1)
                                                                                                                                                                                                    rax_50 = sub_140fb97d0(zx.q(rbp_90), rax_50, 0)
                                                                                                                                                                                            else
                                                                                                                                                                                                rbp_90 = rbp_89 - 1
                                                                                                                                                                                                rax_50 = sub_141777b64(zx.q(rbp_90))

                                                                                                                                                                                                if (rax_50 u<= 1)
                                                                                                                                                                                                    rax_50 = sub_140fb97d0(zx.q(rbp_90), rax_50, 0)

                                                                                                                                                                                            if (rax_50 == 0)
                                                                                                                                                                                                sub_142241140(&data_14237c188)
                                                                                                                                                                                            else
                                                                                                                                                                                                int128_t zmm0_48 = *rax_50
                                                                                                                                                                                                *rax_50 += 1
                                                                                                                                                                                                *(rsp + 0x250) = arg1
                                                                                                                                                                                                *(rsp + 0x240) = arg2
                                                                                                                                                                                                *(rsp + 0x260) = zmm0_48
                                                                                                                                                                                                *(rsp + 0x838) = 3
                                                                                                                                                                                                int64_t rax_51

                                                                                                                                                                                                if (r13_3 == 0)
                                                                                                                                                                                                    rax_51 = 8
                                                                                                                                                                                                label_1416fd23f:
                                                                                                                                                                                                    *(rsp + 0x1100) = r14_1
                                                                                                                                                                                                    *(rsp + 0x1108) = rax_51
                                                                                                                                                                                                    *(rsp + 0x1110) = 0
                                                                                                                                                                                                    *(rsp + 0xf30) = 0
                                                                                                                                                                                                    sub_140447770(rsp + 0x1100, r14_1, rsp + 0xf30)
                                                                                                                                                                                                    *(rsp + 0x5a0) = *(rsp + 0x1100)
                                                                                                                                                                                                    *(rsp + 0x5b0) = *(rsp + 0x1110)

                                                                                                                                                                                                    if (*r12_1 != 0)
                                                                                                                                                                                                        sub_142247c30()

                                                                                                                                                                                                    int32_t rbp_91 = r12_1[3].d
                                                                                                                                                                                                    int128_t* rax_53
                                                                                                                                                                                                    int32_t rbp_92

                                                                                                                                                                                                    if (rbp_91 == 0)
                                                                                                                                                                                                        rbp_92 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                        rax_53 = sub_141777b64(zx.q(rbp_92))

                                                                                                                                                                                                        if (rax_53 u<= 1)
                                                                                                                                                                                                            rax_53 = sub_140fb97d0(zx.q(rbp_92), rax_53, 0)
                                                                                                                                                                                                    else
                                                                                                                                                                                                        rbp_92 = rbp_91 - 1
                                                                                                                                                                                                        rax_53 = sub_141777b64(zx.q(rbp_92))

                                                                                                                                                                                                        if (rax_53 u<= 1)
                                                                                                                                                                                                            rax_53 = sub_140fb97d0(zx.q(rbp_92), rax_53, 0)

                                                                                                                                                                                                    if (rax_53 == 0)
                                                                                                                                                                                                        sub_142241140(&data_14237c188)
                                                                                                                                                                                                    else
                                                                                                                                                                                                        int128_t zmm0_50 = *rax_53
                                                                                                                                                                                                        *rax_53 += 1
                                                                                                                                                                                                        *(rsp + 0x280) = arg1
                                                                                                                                                                                                        *(rsp + 0x270) = arg2
                                                                                                                                                                                                        *(rsp + 0x290) = zmm0_50

                                                                                                                                                                                                        if (*r12_1 != 0)
                                                                                                                                                                                                            sub_142247c30()

                                                                                                                                                                                                        int32_t rbp_93 = r12_1[3].d
                                                                                                                                                                                                        int128_t* rax_54
                                                                                                                                                                                                        int32_t rbp_94

                                                                                                                                                                                                        if (rbp_93 == 0)
                                                                                                                                                                                                            rbp_94 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                            rax_54 = sub_141777b64(zx.q(rbp_94))

                                                                                                                                                                                                            if (rax_54 u<= 1)
                                                                                                                                                                                                                rax_54 = sub_140fb97d0(zx.q(rbp_94), rax_54, 0)
                                                                                                                                                                                                        else
                                                                                                                                                                                                            rbp_94 = rbp_93 - 1
                                                                                                                                                                                                            rax_54 = sub_141777b64(zx.q(rbp_94))

                                                                                                                                                                                                            if (rax_54 u<= 1)
                                                                                                                                                                                                                rax_54 = sub_140fb97d0(zx.q(rbp_94), rax_54, 0)

                                                                                                                                                                                                        if (rax_54 == 0)
                                                                                                                                                                                                            sub_142241140(&data_14237c188)
                                                                                                                                                                                                        else
                                                                                                                                                                                                            int128_t zmm0_51 = *rax_54
                                                                                                                                                                                                            *rax_54 += 1
                                                                                                                                                                                                            *(rsp + 0x2b0) = arg1
                                                                                                                                                                                                            *(rsp + 0x2a0) = arg2
                                                                                                                                                                                                            *(rsp + 0x2c0) = zmm0_51

                                                                                                                                                                                                            if (*r12_1 != 0)
                                                                                                                                                                                                                sub_142247c30()

                                                                                                                                                                                                            int32_t rbp_95 = r12_1[3].d
                                                                                                                                                                                                            int128_t* rax_55
                                                                                                                                                                                                            int32_t rbp_96

                                                                                                                                                                                                            if (rbp_95 == 0)
                                                                                                                                                                                                                rbp_96 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                rax_55 = sub_141777b64(zx.q(rbp_96))

                                                                                                                                                                                                                if (rax_55 u<= 1)
                                                                                                                                                                                                                    rax_55 = sub_140fb97d0(zx.q(rbp_96), rax_55, 0)
                                                                                                                                                                                                            else
                                                                                                                                                                                                                rbp_96 = rbp_95 - 1
                                                                                                                                                                                                                rax_55 = sub_141777b64(zx.q(rbp_96))

                                                                                                                                                                                                                if (rax_55 u<= 1)
                                                                                                                                                                                                                    rax_55 = sub_140fb97d0(zx.q(rbp_96), rax_55, 0)

                                                                                                                                                                                                            if (rax_55 == 0)
                                                                                                                                                                                                                sub_142241140(&data_14237c188)
                                                                                                                                                                                                            else
                                                                                                                                                                                                                int128_t zmm0_52 = *rax_55
                                                                                                                                                                                                                *rax_55 += 1
                                                                                                                                                                                                                *(rsp + 0x2e0) = arg1
                                                                                                                                                                                                                *(rsp + 0x2d0) = arg2
                                                                                                                                                                                                                *(rsp + 0x2f0) = zmm0_52
                                                                                                                                                                                                                __builtin_memset(rsp + 0x720, 0, 0x18)
                                                                                                                                                                                                                __builtin_memset(rsp + 0x740, 0, 0x18)
                                                                                                                                                                                                                __builtin_memset(rsp + 0x760, 0, 0x18)
                                                                                                                                                                                                                __builtin_memset(rsp + 0x780, 0, 0x18)
                                                                                                                                                                                                                *(rsp + 0x7a0) = zx.o(0)
                                                                                                                                                                                                                *(rsp + 0x710) = 0
                                                                                                                                                                                                                *(rsp + 0x718) = 4
                                                                                                                                                                                                                *(rsp + 0x738) = 4
                                                                                                                                                                                                                *(rsp + 0x758) = 4
                                                                                                                                                                                                                *(rsp + 0x778) = 4
                                                                                                                                                                                                                *(rsp + 0x798) = 4
                                                                                                                                                                                                                *(rsp + 0x810) = zx.o(0)
                                                                                                                                                                                                                *(rsp + 0x28) = 0
                                                                                                                                                                                                                *(rsp + 0x450) = 0

                                                                                                                                                                                                                if (*r12_1 != 0)
                                                                                                                                                                                                                    sub_142247c30(zx.o(0))

                                                                                                                                                                                                                int32_t rbp_97 = r12_1[3].d
                                                                                                                                                                                                                int128_t* rax_56
                                                                                                                                                                                                                int32_t rbp_98

                                                                                                                                                                                                                if (rbp_97 == 0)
                                                                                                                                                                                                                    rbp_98 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                    rax_56 = sub_141777b64(zx.q(rbp_98))

                                                                                                                                                                                                                    if (rax_56 u<= 1)
                                                                                                                                                                                                                        rax_56 = sub_140fb97d0(zx.q(rbp_98), rax_56, 0)
                                                                                                                                                                                                                else
                                                                                                                                                                                                                    rbp_98 = rbp_97 - 1
                                                                                                                                                                                                                    rax_56 = sub_141777b64(zx.q(rbp_98))

                                                                                                                                                                                                                    if (rax_56 u<= 1)
                                                                                                                                                                                                                        rax_56 = sub_140fb97d0(zx.q(rbp_98), rax_56, 0)

                                                                                                                                                                                                                if (rax_56 == 0)
                                                                                                                                                                                                                    sub_142241140(&data_14237c188)
                                                                                                                                                                                                                else
                                                                                                                                                                                                                    int128_t zmm0_53 = *rax_56
                                                                                                                                                                                                                    *rax_56 += 1
                                                                                                                                                                                                                    *(rsp + 0x310) = arg1
                                                                                                                                                                                                                    *(rsp + 0x300) = arg2
                                                                                                                                                                                                                    *(rsp + 0x320) = zmm0_53
                                                                                                                                                                                                                    *(rsp + 0x6d4) = 0
                                                                                                                                                                                                                    *(rsp + 0x6cc) = 0

                                                                                                                                                                                                                    if (*r12_1 != 0)
                                                                                                                                                                                                                        sub_142247c30()

                                                                                                                                                                                                                    int32_t rbp_99 = r12_1[3].d
                                                                                                                                                                                                                    int128_t* rax_57
                                                                                                                                                                                                                    int32_t rbp_100

                                                                                                                                                                                                                    if (rbp_99 == 0)
                                                                                                                                                                                                                        rbp_100 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                        rax_57 = sub_141777b64(zx.q(rbp_100))

                                                                                                                                                                                                                        if (rax_57 u<= 1)
                                                                                                                                                                                                                            rax_57 = sub_140fb97d0(zx.q(rbp_100), rax_57, 0)
                                                                                                                                                                                                                    else
                                                                                                                                                                                                                        rbp_100 = rbp_99 - 1
                                                                                                                                                                                                                        rax_57 = sub_141777b64(zx.q(rbp_100))

                                                                                                                                                                                                                        if (rax_57 u<= 1)
                                                                                                                                                                                                                            rax_57 = sub_140fb97d0(zx.q(rbp_100), rax_57, 0)

                                                                                                                                                                                                                    if (rax_57 == 0)
                                                                                                                                                                                                                        sub_142241140(&data_14237c188)
                                                                                                                                                                                                                    else
                                                                                                                                                                                                                        *(rsp + 0x6c0) = 0
                                                                                                                                                                                                                        *(rsp + 0x6c8) = 0
                                                                                                                                                                                                                        *(rsp + 0x703) = 0
                                                                                                                                                                                                                        *(rsp + 0x688) = 0
                                                                                                                                                                                                                        __builtin_memset(rsp + 0x6dc, 0, 0x1d)
                                                                                                                                                                                                                        int128_t zmm0_54 = *rax_57
                                                                                                                                                                                                                        *rax_57 += 1
                                                                                                                                                                                                                        *(rsp + 0x6a0) = arg1
                                                                                                                                                                                                                        *(rsp + 0x690) = arg2
                                                                                                                                                                                                                        *(rsp + 0x6b0) = zmm0_54
                                                                                                                                                                                                                        *(rsp + 0x670) = 0
                                                                                                                                                                                                                        *(rsp + 0x678) = 4
                                                                                                                                                                                                                        *(rsp + 0x680) = 0
                                                                                                                                                                                                                        *(rsp + 0x6d8) = 0
                                                                                                                                                                                                                        *(rsp + 0x480) = 0
                                                                                                                                                                                                                        *(rsp + 0x488) = 8
                                                                                                                                                                                                                        *(rsp + 0x490) = 0
                                                                                                                                                                                                                        *(rsp + 0x498) = 0
                                                                                                                                                                                                                        *(rsp + 0x4a0) = 8
                                                                                                                                                                                                                        *(rsp + 0x4a8) = 0
                                                                                                                                                                                                                        *(rsp + 0x4b0) = 0
                                                                                                                                                                                                                        *(rsp + 0x4b8) = 8
                                                                                                                                                                                                                        *(rsp + 0x4c0) = 0
                                                                                                                                                                                                                        *(rsp + 0x4c8) = 0
                                                                                                                                                                                                                        *(rsp + 0x4d0) = 8
                                                                                                                                                                                                                        *(rsp + 0x4d8) = 0

                                                                                                                                                                                                                        if (*r12_1 != 0)
                                                                                                                                                                                                                            sub_142247c30()

                                                                                                                                                                                                                        int32_t rbp_101 = r12_1[3].d
                                                                                                                                                                                                                        int128_t* rax_58
                                                                                                                                                                                                                        int32_t rbp_102

                                                                                                                                                                                                                        if (rbp_101 == 0)
                                                                                                                                                                                                                            rbp_102 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                            rax_58 = sub_141777b64(zx.q(rbp_102))

                                                                                                                                                                                                                            if (rax_58 u<= 1)
                                                                                                                                                                                                                                rax_58 = sub_140fb97d0(zx.q(rbp_102), rax_58, 0)
                                                                                                                                                                                                                        else
                                                                                                                                                                                                                            rbp_102 = rbp_101 - 1
                                                                                                                                                                                                                            rax_58 = sub_141777b64(zx.q(rbp_102))

                                                                                                                                                                                                                            if (rax_58 u<= 1)
                                                                                                                                                                                                                                rax_58 = sub_140fb97d0(zx.q(rbp_102), rax_58, 0)

                                                                                                                                                                                                                        if (rax_58 == 0)
                                                                                                                                                                                                                            sub_142241140(&data_14237c188)
                                                                                                                                                                                                                        else
                                                                                                                                                                                                                            int128_t zmm0_55 = *rax_58
                                                                                                                                                                                                                            *rax_58 += 1
                                                                                                                                                                                                                            *(rsp + 0x340) = arg1
                                                                                                                                                                                                                            *(rsp + 0x330) = arg2
                                                                                                                                                                                                                            *(rsp + 0x350) = zmm0_55
                                                                                                                                                                                                                            *(rsp + 0x5f0) = 0
                                                                                                                                                                                                                            *(rsp + 0x5c0) = 0
                                                                                                                                                                                                                            *(rsp + 0x5c8) = 4
                                                                                                                                                                                                                            *(rsp + 0x5d0) = zx.o(0)
                                                                                                                                                                                                                            *(rsp + 0x5e0) = 8
                                                                                                                                                                                                                            *(rsp + 0x5e8) = 0
                                                                                                                                                                                                                            *(rsp + 0x634) = 0
                                                                                                                                                                                                                            __builtin_memset(rsp + 0x600, 0, 0x1c)
                                                                                                                                                                                                                            *(rsp + 0x1100) = -1

                                                                                                                                                                                                                            if (*r12_1 != 0)
                                                                                                                                                                                                                                sub_142247c30(zx.o(0))

                                                                                                                                                                                                                            int32_t rbp_103 = r12_1[3].d
                                                                                                                                                                                                                            int128_t* rax_59
                                                                                                                                                                                                                            int32_t rbp_104

                                                                                                                                                                                                                            if (rbp_103 == 0)
                                                                                                                                                                                                                                rbp_104 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                                rax_59 = sub_141777b64(zx.q(rbp_104))

                                                                                                                                                                                                                                if (rax_59 u<= 1)
                                                                                                                                                                                                                                    rax_59 = sub_140fb97d0(zx.q(rbp_104), rax_59, 0)
                                                                                                                                                                                                                            else
                                                                                                                                                                                                                                rbp_104 = rbp_103 - 1
                                                                                                                                                                                                                                rax_59 = sub_141777b64(zx.q(rbp_104))

                                                                                                                                                                                                                                if (rax_59 u<= 1)
                                                                                                                                                                                                                                    rax_59 = sub_140fb97d0(zx.q(rbp_104), rax_59, 0)

                                                                                                                                                                                                                            if (rax_59 == 0)
                                                                                                                                                                                                                                sub_142241140(&data_14237c188)
                                                                                                                                                                                                                            else
                                                                                                                                                                                                                                int128_t zmm0_56 = *rax_59
                                                                                                                                                                                                                                *rax_59 += 1
                                                                                                                                                                                                                                *(rsp + 0x370) = arg1
                                                                                                                                                                                                                                *(rsp + 0x360) = arg2
                                                                                                                                                                                                                                *(rsp + 0x380) = zmm0_56

                                                                                                                                                                                                                                if (*r12_1 != 0)
                                                                                                                                                                                                                                    sub_142247c30()

                                                                                                                                                                                                                                int32_t rbp_105 = r12_1[3].d
                                                                                                                                                                                                                                int128_t* rax_60
                                                                                                                                                                                                                                int32_t rbp_106

                                                                                                                                                                                                                                if (rbp_105 == 0)
                                                                                                                                                                                                                                    rbp_106 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                                    rax_60 = sub_141777b64(zx.q(rbp_106))

                                                                                                                                                                                                                                    if (rax_60 u<= 1)
                                                                                                                                                                                                                                        rax_60 = sub_140fb97d0(zx.q(rbp_106), rax_60, 0)
                                                                                                                                                                                                                                else
                                                                                                                                                                                                                                    rbp_106 = rbp_105 - 1
                                                                                                                                                                                                                                    rax_60 = sub_141777b64(zx.q(rbp_106))

                                                                                                                                                                                                                                    if (rax_60 u<= 1)
                                                                                                                                                                                                                                        rax_60 = sub_140fb97d0(zx.q(rbp_106), rax_60, 0)

                                                                                                                                                                                                                                if (rax_60 == 0)
                                                                                                                                                                                                                                    sub_142241140(&data_14237c188)
                                                                                                                                                                                                                                else
                                                                                                                                                                                                                                    int128_t zmm0_57 = *rax_60
                                                                                                                                                                                                                                    *rax_60 += 1
                                                                                                                                                                                                                                    *(rsp + 0x3a0) = arg1
                                                                                                                                                                                                                                    *(rsp + 0x390) = arg2
                                                                                                                                                                                                                                    *(rsp + 0x3b0) = zmm0_57

                                                                                                                                                                                                                                    if (*r12_1 != 0)
                                                                                                                                                                                                                                        sub_142247c30()

                                                                                                                                                                                                                                    int32_t rbp_107 = r12_1[3].d
                                                                                                                                                                                                                                    int128_t* rax_61
                                                                                                                                                                                                                                    int32_t rbp_108

                                                                                                                                                                                                                                    if (rbp_107 == 0)
                                                                                                                                                                                                                                        rbp_108 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                                        rax_61 = sub_141777b64(zx.q(rbp_108))

                                                                                                                                                                                                                                        if (rax_61 u<= 1)
                                                                                                                                                                                                                                            rax_61 = sub_140fb97d0(zx.q(rbp_108), rax_61, 0)
                                                                                                                                                                                                                                    else
                                                                                                                                                                                                                                        rbp_108 = rbp_107 - 1
                                                                                                                                                                                                                                        rax_61 = sub_141777b64(zx.q(rbp_108))

                                                                                                                                                                                                                                        if (rax_61 u<= 1)
                                                                                                                                                                                                                                            rax_61 = sub_140fb97d0(zx.q(rbp_108), rax_61, 0)

                                                                                                                                                                                                                                    if (rax_61 == 0)
                                                                                                                                                                                                                                        sub_142241140(&data_14237c188)
                                                                                                                                                                                                                                    else
                                                                                                                                                                                                                                        int128_t zmm0_58 = *rax_61
                                                                                                                                                                                                                                        *rax_61 += 1
                                                                                                                                                                                                                                        *(rsp + 0x3d0) = arg1
                                                                                                                                                                                                                                        *(rsp + 0x3c0) = arg2
                                                                                                                                                                                                                                        *(rsp + 0x3e0) = zmm0_58

                                                                                                                                                                                                                                        if (*r12_1 != 0)
                                                                                                                                                                                                                                            sub_142247c30()

                                                                                                                                                                                                                                        int32_t rbp_109 = r12_1[3].d
                                                                                                                                                                                                                                        int128_t* rax_62
                                                                                                                                                                                                                                        int32_t rbp_110

                                                                                                                                                                                                                                        if (rbp_109 == 0)
                                                                                                                                                                                                                                            rbp_110 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                                            rax_62 = sub_141777b64(zx.q(rbp_110))

                                                                                                                                                                                                                                            if (rax_62 u<= 1)
                                                                                                                                                                                                                                                rax_62 = sub_140fb97d0(zx.q(rbp_110), rax_62, 0)
                                                                                                                                                                                                                                        else
                                                                                                                                                                                                                                            rbp_110 = rbp_109 - 1
                                                                                                                                                                                                                                            rax_62 = sub_141777b64(zx.q(rbp_110))

                                                                                                                                                                                                                                            if (rax_62 u<= 1)
                                                                                                                                                                                                                                                rax_62 = sub_140fb97d0(zx.q(rbp_110), rax_62, 0)

                                                                                                                                                                                                                                        if (rax_62 == 0)
                                                                                                                                                                                                                                            sub_142241140(&data_14237c188)
                                                                                                                                                                                                                                        else
                                                                                                                                                                                                                                            int128_t zmm0_59 = *rax_62
                                                                                                                                                                                                                                            *rax_62 += 1
                                                                                                                                                                                                                                            *(rsp + 0x400) = arg1
                                                                                                                                                                                                                                            *(rsp + 0x3f0) = arg2
                                                                                                                                                                                                                                            *(rsp + 0x410) = zmm0_59
                                                                                                                                                                                                                                            *(rsp + 0x4e0) = 0
                                                                                                                                                                                                                                            *(rsp + 0x4e8) = 8
                                                                                                                                                                                                                                            *(rsp + 0x4f0) = 0

                                                                                                                                                                                                                                            if (*r12_1 != 0)
                                                                                                                                                                                                                                                sub_142247c30()

                                                                                                                                                                                                                                            int32_t rbp_111 = r12_1[3].d
                                                                                                                                                                                                                                            int128_t* rax_63
                                                                                                                                                                                                                                            int32_t rbp_112

                                                                                                                                                                                                                                            if (rbp_111 == 0)
                                                                                                                                                                                                                                                rbp_112 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                                                rax_63 = sub_141777b64(zx.q(rbp_112))

                                                                                                                                                                                                                                                if (rax_63 u<= 1)
                                                                                                                                                                                                                                                    rax_63 = sub_140fb97d0(zx.q(rbp_112), rax_63, 0)
                                                                                                                                                                                                                                            else
                                                                                                                                                                                                                                                rbp_112 = rbp_111 - 1
                                                                                                                                                                                                                                                rax_63 = sub_141777b64(zx.q(rbp_112))

                                                                                                                                                                                                                                                if (rax_63 u<= 1)
                                                                                                                                                                                                                                                    rax_63 = sub_140fb97d0(zx.q(rbp_112), rax_63, 0)

                                                                                                                                                                                                                                            if (rax_63 == 0)
                                                                                                                                                                                                                                                sub_142241140(&data_14237c188)
                                                                                                                                                                                                                                            else
                                                                                                                                                                                                                                                int128_t zmm0_60 = *rax_63
                                                                                                                                                                                                                                                *rax_63 += 1
                                                                                                                                                                                                                                                *(rsp + 0x430) = arg1
                                                                                                                                                                                                                                                *(rsp + 0x420) = arg2
                                                                                                                                                                                                                                                *(rsp + 0x440) = zmm0_60
                                                                                                                                                                                                                                                *(rsp + 0x4f8) = 0
                                                                                                                                                                                                                                                *(rsp + 0x500) = 8
                                                                                                                                                                                                                                                *(rsp + 0x508) = 0
                                                                                                                                                                                                                                                *(rsp + 0xf38) = -1

                                                                                                                                                                                                                                                if (*r12_1 != 0)
                                                                                                                                                                                                                                                    sub_142247c30()

                                                                                                                                                                                                                                                int32_t rbp_113 = r12_1[3].d
                                                                                                                                                                                                                                                int128_t* rax_64
                                                                                                                                                                                                                                                int32_t rbp_114

                                                                                                                                                                                                                                                if (rbp_113 == 0)
                                                                                                                                                                                                                                                    rbp_114 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                                                    rax_64 = sub_141777b64(zx.q(rbp_114))

                                                                                                                                                                                                                                                    if (rax_64 u<= 1)
                                                                                                                                                                                                                                                        rax_64 = sub_140fb97d0(zx.q(rbp_114), rax_64, 0)
                                                                                                                                                                                                                                                else
                                                                                                                                                                                                                                                    rbp_114 = rbp_113 - 1
                                                                                                                                                                                                                                                    rax_64 = sub_141777b64(zx.q(rbp_114))

                                                                                                                                                                                                                                                    if (rax_64 u<= 1)
                                                                                                                                                                                                                                                        rax_64 = sub_140fb97d0(zx.q(rbp_114), rax_64, 0)

                                                                                                                                                                                                                                                if (rax_64 == 0)
                                                                                                                                                                                                                                                    sub_142241140(&data_14237c188)
                                                                                                                                                                                                                                                else
                                                                                                                                                                                                                                                    int128_t zmm0_61 = *rax_64
                                                                                                                                                                                                                                                    *rax_64 += 1
                                                                                                                                                                                                                                                    *(rsp + 0x40) = arg1
                                                                                                                                                                                                                                                    *(rsp + 0x30) = arg2
                                                                                                                                                                                                                                                    *(rsp + 0x50) = zmm0_61

                                                                                                                                                                                                                                                    if (*r12_1 != 0)
                                                                                                                                                                                                                                                        sub_142247c30()

                                                                                                                                                                                                                                                    int32_t rbp_115 = r12_1[3].d
                                                                                                                                                                                                                                                    int128_t* rax_65
                                                                                                                                                                                                                                                    int32_t rbp_116

                                                                                                                                                                                                                                                    if (rbp_115 == 0)
                                                                                                                                                                                                                                                        rbp_116 = sub_14221cf20(data_14233b210)
                                                                                                                                                                                                                                                        rax_65 = sub_141777b64(zx.q(rbp_116))

                                                                                                                                                                                                                                                        if (rax_65 u<= 1)
                                                                                                                                                                                                                                                            rax_65 = sub_140fb97d0(zx.q(rbp_116), rax_65, 0)
                                                                                                                                                                                                                                                    else
                                                                                                                                                                                                                                                        rbp_116 = rbp_115 - 1
                                                                                                                                                                                                                                                        rax_65 = sub_141777b64(zx.q(rbp_116))

                                                                                                                                                                                                                                                        if (rax_65 u<= 1)
                                                                                                                                                                                                                                                            rax_65 = sub_140fb97d0(zx.q(rbp_116), rax_65, 0)

                                                                                                                                                                                                                                                    if (rax_65 != 0)
                                                                                                                                                                                                                                                        int128_t zmm0_62 = *(rsp + 0x30)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x40)
                                                                                                                                                                                                                                                        *(rsp + 0x530) = *(rsp + 0x50)
                                                                                                                                                                                                                                                        *(rsp + 0x520) = zmm1
                                                                                                                                                                                                                                                        *(rsp + 0x510) = zmm0_62
                                                                                                                                                                                                                                                        arg3 = *rax_65
                                                                                                                                                                                                                                                        *rax_65 += 1
                                                                                                                                                                                                                                                        *(rsp + 0x550) = arg1
                                                                                                                                                                                                                                                        *(rsp + 0x540) = arg2
                                                                                                                                                                                                                                                        zmm0_62 = *(rsp + 0x330)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x340)
                                                                                                                                                                                                                                                        *(rsp + 0x50) = *(rsp + 0x350)
                                                                                                                                                                                                                                                        *(rsp + 0x40) = zmm1
                                                                                                                                                                                                                                                        *(rsp + 0x30) = zmm0_62
                                                                                                                                                                                                                                                        zmm0_62 = *(rsp + 0x5c0)
                                                                                                                                                                                                                                                        zmm2 = *(rsp + 0x5e0)
                                                                                                                                                                                                                                                        zmm3 = *(rsp + 0x5f0)
                                                                                                                                                                                                                                                        *(result + 0x70) = *(rsp + 0x5d0)
                                                                                                                                                                                                                                                        *(result + 0x80) = zmm2
                                                                                                                                                                                                                                                        *(result + 0x90) = zmm3
                                                                                                                                                                                                                                                        *(result + 0xa0) = *(rsp + 0x600)
                                                                                                                                                                                                                                                        *(result + 0xb0) = *(rsp + 0x610)
                                                                                                                                                                                                                                                        *(result + 0xc0) = *(rsp + 0x620)
                                                                                                                                                                                                                                                        result[0x1a] = *(rsp + 0x630)
                                                                                                                                                                                                                                                        *(result + 0x60) = zmm0_62
                                                                                                                                                                                                                                                        result[0x1b] = 0
                                                                                                                                                                                                                                                        result[0x1c] = 8
                                                                                                                                                                                                                                                        result[0x1d] = 0
                                                                                                                                                                                                                                                        sub_1422a29e0(&result[0x39], rsp + 0x1100, 0x270)
                                                                                                                                                                                                                                                        result[0x1e] = 0
                                                                                                                                                                                                                                                        result[0x1f] = 4
                                                                                                                                                                                                                                                        *(result + 0x100) = zx.o(0)
                                                                                                                                                                                                                                                        result[0x22] = 4
                                                                                                                                                                                                                                                        *(result + 0x118) = zx.o(0)
                                                                                                                                                                                                                                                        result[0x25] = 4
                                                                                                                                                                                                                                                        *(result + 0x130) = zx.o(0)
                                                                                                                                                                                                                                                        result[0x28] = 4
                                                                                                                                                                                                                                                        *(result + 0x148) = zx.o(0)
                                                                                                                                                                                                                                                        result[0xac] = -1
                                                                                                                                                                                                                                                        result[0x2b] = 8
                                                                                                                                                                                                                                                        result[0x2c] = 0
                                                                                                                                                                                                                                                        int128_t zmm0_63 = *(rsp + 0x360)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x370)
                                                                                                                                                                                                                                                        *(result + 0x6c0) = *(rsp + 0x380)
                                                                                                                                                                                                                                                        *(result + 0x6b0) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x6a0) = zmm0_63
                                                                                                                                                                                                                                                        zmm0_63 = *(rsp + 0x390)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x3a0)
                                                                                                                                                                                                                                                        *(result + 0x6f0) = *(rsp + 0x3b0)
                                                                                                                                                                                                                                                        *(result + 0x6e0) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x6d0) = zmm0_63
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x3d0)
                                                                                                                                                                                                                                                        zmm2 = *(rsp + 0x3e0)
                                                                                                                                                                                                                                                        *(result + 0x700) = *(rsp + 0x3c0)
                                                                                                                                                                                                                                                        *(result + 0x710) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x720) = zmm2
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x400)
                                                                                                                                                                                                                                                        zmm2 = *(rsp + 0x410)
                                                                                                                                                                                                                                                        *(result + 0x730) = *(rsp + 0x3f0)
                                                                                                                                                                                                                                                        *(result + 0x740) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x750) = zmm2
                                                                                                                                                                                                                                                        result[0x2d] = 0
                                                                                                                                                                                                                                                        result[0x2e] = 4
                                                                                                                                                                                                                                                        result[0x2f] = 0
                                                                                                                                                                                                                                                        result[0x32] = *(rsp + 0x4f0)
                                                                                                                                                                                                                                                        *(result + 0x180) = *(rsp + 0x4e0)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x430)
                                                                                                                                                                                                                                                        zmm2 = *(rsp + 0x440)
                                                                                                                                                                                                                                                        *(result + 0x760) = *(rsp + 0x420)
                                                                                                                                                                                                                                                        *(result + 0x780) = zmm2
                                                                                                                                                                                                                                                        *(result + 0x770) = zmm1
                                                                                                                                                                                                                                                        result[0x35] = *(rsp + 0x508)
                                                                                                                                                                                                                                                        *(result + 0x198) = *(rsp + 0x4f8)
                                                                                                                                                                                                                                                        sub_1422a29e0(&result[0x87], rsp + 0xf30, 0x110)
                                                                                                                                                                                                                                                        result[0x36] = 0
                                                                                                                                                                                                                                                        result[0x37] = 4
                                                                                                                                                                                                                                                        result[0x38] = 0
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x520)
                                                                                                                                                                                                                                                        zmm2 = *(rsp + 0x530)
                                                                                                                                                                                                                                                        zmm3 = *(rsp + 0x540)
                                                                                                                                                                                                                                                        *(rsp + 0x860) = *(rsp + 0x510)
                                                                                                                                                                                                                                                        *(rsp + 0x870) = zmm1
                                                                                                                                                                                                                                                        *(rsp + 0x880) = zmm2
                                                                                                                                                                                                                                                        *(rsp + 0x890) = zmm3
                                                                                                                                                                                                                                                        *(rsp + 0x8a0) = *(rsp + 0x550)
                                                                                                                                                                                                                                                        *(rsp + 0x1116) = *(rsp + 0x4c0)
                                                                                                                                                                                                                                                        *(rsp + 0x1106) = *(rsp + 0x4b0)
                                                                                                                                                                                                                                                        result[0xff] = *(rsp + 0x4d8)
                                                                                                                                                                                                                                                        *(result + 0x7e8) = *(rsp + 0x4c8)
                                                                                                                                                                                                                                                        *(rsp + 0xf40) = 0
                                                                                                                                                                                                                                                        *(rsp + 0xf38) = 0
                                                                                                                                                                                                                                                        result[0x2d5] = *(rsp + 0x668)
                                                                                                                                                                                                                                                        int128_t zmm0_64 = *(rsp + 0x638)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x648)
                                                                                                                                                                                                                                                        *(result + 0x1698) = *(rsp + 0x658)
                                                                                                                                                                                                                                                        *(result + 0x1688) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1678) = zmm0_64
                                                                                                                                                                                                                                                        *(result + 0x1724) = rdx
                                                                                                                                                                                                                                                        sub_1422a29e0(&result[0x101], rsp + 0x1370, 0x1c8)
                                                                                                                                                                                                                                                        sub_1422a29e0(&result[0x252], rsp + 0x1040, 0xb8)
                                                                                                                                                                                                                                                        result[0x2e5].d = 0
                                                                                                                                                                                                                                                        *(result + 0x9d0) = *(rsp + 0x580)
                                                                                                                                                                                                                                                        result[0x13c] = *(rsp + 0x590)
                                                                                                                                                                                                                                                        result[0x2e2].d = 0
                                                                                                                                                                                                                                                        int128_t zmm0_65 = *(rsp + 0x120)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x130)
                                                                                                                                                                                                                                                        *(result + 0x1368) = *(rsp + 0x140)
                                                                                                                                                                                                                                                        *(result + 0x1358) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1348) = zmm0_65
                                                                                                                                                                                                                                                        zmm0_65 = *(rsp + 0x150)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x160)
                                                                                                                                                                                                                                                        *(result + 0x1398) = *(rsp + 0x170)
                                                                                                                                                                                                                                                        *(result + 0x1388) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1378) = zmm0_65
                                                                                                                                                                                                                                                        zmm0_65 = *(rsp + 0x180)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x190)
                                                                                                                                                                                                                                                        *(result + 0x13c8) = *(rsp + 0x1a0)
                                                                                                                                                                                                                                                        *(result + 0x13b8) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x13a8) = zmm0_65
                                                                                                                                                                                                                                                        zmm0_65 = *(rsp + 0x1b0)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x1c0)
                                                                                                                                                                                                                                                        *(result + 0x13f8) = *(rsp + 0x1d0)
                                                                                                                                                                                                                                                        *(result + 0x13e8) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x13d8) = zmm0_65
                                                                                                                                                                                                                                                        zmm0_65 = *(rsp + 0x1e0)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x1f0)
                                                                                                                                                                                                                                                        *(result + 0x1428) = *(rsp + 0x200)
                                                                                                                                                                                                                                                        *(result + 0x1418) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1408) = zmm0_65
                                                                                                                                                                                                                                                        zmm0_65 = *(rsp + 0x210)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x220)
                                                                                                                                                                                                                                                        *(result + 0x1458) = *(rsp + 0x230)
                                                                                                                                                                                                                                                        *(result + 0x1448) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1438) = zmm0_65
                                                                                                                                                                                                                                                        zmm0_65 = *(rsp + 0x240)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x250)
                                                                                                                                                                                                                                                        *(result + 0x1488) = *(rsp + 0x260)
                                                                                                                                                                                                                                                        *(result + 0x1478) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1468) = zmm0_65
                                                                                                                                                                                                                                                        zmm0_65 = *(rsp + 0x820)
                                                                                                                                                                                                                                                        *(result + 0x16c0) = *(rsp + 0x830)
                                                                                                                                                                                                                                                        *(result + 0x16b0) = zmm0_65
                                                                                                                                                                                                                                                        result[0x13d] = 0
                                                                                                                                                                                                                                                        result[0x13e] = 4
                                                                                                                                                                                                                                                        result[0x13f] = 0
                                                                                                                                                                                                                                                        result[0x142] = *(rsp + 0x5b0)
                                                                                                                                                                                                                                                        *(result + 0xa00) = *(rsp + 0x5a0)
                                                                                                                                                                                                                                                        zmm0_65 = *(rsp + 0x270)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x280)
                                                                                                                                                                                                                                                        *(result + 0x14b8) = *(rsp + 0x290)
                                                                                                                                                                                                                                                        *(result + 0x14a8) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1498) = zmm0_65
                                                                                                                                                                                                                                                        sub_1422a29e0(&result[0x143], rsp + 0x8b0, 0x678)
                                                                                                                                                                                                                                                        int128_t zmm0_66 = *(rsp + 0x7b0)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x7c0)
                                                                                                                                                                                                                                                        *(result + 0x14e8) = *(rsp + 0x7d0)
                                                                                                                                                                                                                                                        *(result + 0x14d8) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x14c8) = zmm0_66
                                                                                                                                                                                                                                                        zmm0_66 = *(rsp + 0x7e0)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x7f0)
                                                                                                                                                                                                                                                        *(result + 0x1518) = *(rsp + 0x800)
                                                                                                                                                                                                                                                        *(result + 0x1508) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x14f8) = zmm0_66
                                                                                                                                                                                                                                                        zmm0_66 = *(rsp + 0x60)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x70)
                                                                                                                                                                                                                                                        *(result + 0x1548) = *(rsp + 0x80)
                                                                                                                                                                                                                                                        *(result + 0x1538) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1528) = zmm0_66
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0xa0)
                                                                                                                                                                                                                                                        zmm2 = *(rsp + 0xb0)
                                                                                                                                                                                                                                                        *(result + 0x1558) = *(rsp + 0x90)
                                                                                                                                                                                                                                                        *(result + 0x1568) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1578) = zmm2
                                                                                                                                                                                                                                                        zmm0_66 = *(rsp + 0xc0)
                                                                                                                                                                                                                                                        zmm2 = *(rsp + 0xe0)
                                                                                                                                                                                                                                                        *(result + 0x1598) = *(rsp + 0xd0)
                                                                                                                                                                                                                                                        *(result + 0x15a8) = zmm2
                                                                                                                                                                                                                                                        *(result + 0x1588) = zmm0_66
                                                                                                                                                                                                                                                        result[0x212] = 0
                                                                                                                                                                                                                                                        result[0x213] = 4
                                                                                                                                                                                                                                                        result[0x214] = 0
                                                                                                                                                                                                                                                        zmm0_66 = *(rsp + 0xf0)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x100)
                                                                                                                                                                                                                                                        *(result + 0x15d8) = *(rsp + 0x110)
                                                                                                                                                                                                                                                        *(result + 0x15c8) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x15b8) = zmm0_66
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x2b0)
                                                                                                                                                                                                                                                        zmm2 = *(rsp + 0x2c0)
                                                                                                                                                                                                                                                        *(result + 0x15e8) = *(rsp + 0x2a0)
                                                                                                                                                                                                                                                        *(result + 0x15f8) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1608) = zmm2
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x2e0)
                                                                                                                                                                                                                                                        zmm2 = *(rsp + 0x2f0)
                                                                                                                                                                                                                                                        *(result + 0x1618) = *(rsp + 0x2d0)
                                                                                                                                                                                                                                                        *(result + 0x1628) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1638) = zmm2
                                                                                                                                                                                                                                                        result[0x215] = 0
                                                                                                                                                                                                                                                        result[0x216] = 4
                                                                                                                                                                                                                                                        *(result + 0x10b8) = zx.o(0)
                                                                                                                                                                                                                                                        result[0x219] = 4
                                                                                                                                                                                                                                                        result[0x21a] = 0
                                                                                                                                                                                                                                                        sub_1422a29e0(&result[0x21b], rsp + 0x710, 0xa0)
                                                                                                                                                                                                                                                        result[0x22f] = 0
                                                                                                                                                                                                                                                        result[0x230] = 4
                                                                                                                                                                                                                                                        *(result + 0x1188) = *(rsp + 0x810)
                                                                                                                                                                                                                                                        result[0x2da] = 0
                                                                                                                                                                                                                                                        result[0x2db] = *(rsp + 0x28)
                                                                                                                                                                                                                                                        result[0x233] = 0
                                                                                                                                                                                                                                                        result[0x234] = 4
                                                                                                                                                                                                                                                        result[0x235] = 0
                                                                                                                                                                                                                                                        *(result + 0x173c) = 0x10000
                                                                                                                                                                                                                                                        result[0x2e8].b = 0
                                                                                                                                                                                                                                                        *(result + 0x1734) = 0
                                                                                                                                                                                                                                                        *(result + 0x172c) = 0
                                                                                                                                                                                                                                                        int128_t zmm0_67 = *(rsp + 0x450)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x460)
                                                                                                                                                                                                                                                        *(result + 0x1700) = *(rsp + 0x470)
                                                                                                                                                                                                                                                        *(result + 0x16f0) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x16e0) = zmm0_67
                                                                                                                                                                                                                                                        *(result + 0x1741) = 0
                                                                                                                                                                                                                                                        zmm0_67 = *(rsp + 0x300)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x310)
                                                                                                                                                                                                                                                        *(result + 0x1668) = *(rsp + 0x320)
                                                                                                                                                                                                                                                        *(result + 0x1658) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x1648) = zmm0_67
                                                                                                                                                                                                                                                        sub_1422a29e0(&result[0x236], rsp + 0x670, 0x98)
                                                                                                                                                                                                                                                        *(result + 0x1248) = *(rsp + 0x480)
                                                                                                                                                                                                                                                        result[0x24b] = *(rsp + 0x490)
                                                                                                                                                                                                                                                        *(result + 0x1260) = *(rsp + 0x498)
                                                                                                                                                                                                                                                        result[0x24e] = *(rsp + 0x4a8)
                                                                                                                                                                                                                                                        result[0x24f] = 0
                                                                                                                                                                                                                                                        result[0x250] = 4
                                                                                                                                                                                                                                                        result[0x251] = 0
                                                                                                                                                                                                                                                        *result = 0
                                                                                                                                                                                                                                                        result[4] = 0
                                                                                                                                                                                                                                                        result[8] = 0
                                                                                                                                                                                                                                                        result[9] = 1
                                                                                                                                                                                                                                                        result[0xa] = 0
                                                                                                                                                                                                                                                        result[0xb].b = 0
                                                                                                                                                                                                                                                        result[0xaf].d = 0
                                                                                                                                                                                                                                                        result[0xb2].d = 0
                                                                                                                                                                                                                                                        result[0xb6].d = 0xffffffff
                                                                                                                                                                                                                                                        *(result + 0x610) = *(rsp + 0x8a0)
                                                                                                                                                                                                                                                        *(result + 0x604) = *(rsp + 0x894)
                                                                                                                                                                                                                                                        *(result + 0x5f4) = *(rsp + 0x884)
                                                                                                                                                                                                                                                        int128_t zmm0_68 = *(rsp + 0x844)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x854)
                                                                                                                                                                                                                                                        zmm2 = *(rsp + 0x864)
                                                                                                                                                                                                                                                        *(result + 0x5e4) = *(rsp + 0x874)
                                                                                                                                                                                                                                                        *(result + 0x5d4) = zmm2
                                                                                                                                                                                                                                                        *(result + 0x5c4) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x5b4) = zmm0_68
                                                                                                                                                                                                                                                        *(result + 0x620) = arg3
                                                                                                                                                                                                                                                        result[0xc8].b = 2
                                                                                                                                                                                                                                                        *(result + 0x654) = 2
                                                                                                                                                                                                                                                        result[0xcd].b = 2
                                                                                                                                                                                                                                                        zmm0_68 = *(rsp + 0x30)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x40)
                                                                                                                                                                                                                                                        *(result + 0x690) = *(rsp + 0x50)
                                                                                                                                                                                                                                                        *(result + 0x680) = zmm1
                                                                                                                                                                                                                                                        *(result + 0x670) = zmm0_68
                                                                                                                                                                                                                                                        result[0xf2] = 0
                                                                                                                                                                                                                                                        result[0xf6] = 0
                                                                                                                                                                                                                                                        result[0xf9].w = *(rsp + 0xf40)
                                                                                                                                                                                                                                                        *(result + 0x7b8) = *(rsp + 0xf30)
                                                                                                                                                                                                                                                        zmm1 = *(rsp + 0x110e)
                                                                                                                                                                                                                                                        *(result + 0x7ca) = *(rsp + 0x1100)
                                                                                                                                                                                                                                                        *(result + 0x7d8) = zmm1
                                                                                                                                                                                                                                                        result[0x100].b = 0
                                                                                                                                                                                                                                                        result[0x2e7].d = 1
                                                                                                                                                                                                                                                        *(rsp + 0x1540)
                                                                                                                                                                                                                                                        *(rsp + 0x1550)
                                                                                                                                                                                                                                                        *(rsp + 0x1560)
                                                                                                                                                                                                                                                        *(rsp + 0x1578)
                                                                                                                                                                                                                                                        *(rsp + 0x1580)
                                                                                                                                                                                                                                                        *(rsp + 0x1588)
                                                                                                                                                                                                                                                        *(rsp + 0x1590)
                                                                                                                                                                                                                                                        *(rsp + 0x1598)
                                                                                                                                                                                                                                                        *(rsp + 0x15a0)
                                                                                                                                                                                                                                                        *(rsp + 0x15a8)
                                                                                                                                                                                                                                                        *(rsp + 0x15b0)
                                                                                                                                                                                                                                                        return result

                                                                                                                                                                                                                                                    sub_142241140(&data_14237c188)
                                                                                                                                                                                                else
                                                                                                                                                                                                    int64_t r15_3 = r14_1 << 4
                                                                                                                                                                                                    sub_141777b50()
                                                                                                                                                                                                    rax_51 = sub_141777b10(r15_3, 8)

                                                                                                                                                                                                    if (rax_51 != 0)
                                                                                                                                                                                                        goto label_1416fd23f

                                                                                                                                                                                                    sub_14228106f(8, r15_3)
    else
        sub_141777b50(rcx)
        rax_2 = sub_141777b10(rsi_2, 8)

        if (rax_2 != 0)
            goto label_1416fbc08

        sub_14228106f(8, rsi_2)

trap(6)