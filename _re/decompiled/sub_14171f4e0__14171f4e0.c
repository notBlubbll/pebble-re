// sub_14171f4e0 @ 0x14171f4e0  (C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe)
int64_t var_48
int64_t* r14 = &var_48
sub_14224a2a0(&var_48, "PEBBLE_LAYOUTstreamednormalsrc/dye.rs", 0xd)
int64_t rdx = var_48
int64_t* var_30

if (rdx == -2)
    r14 = var_30
int64_t* var_38

if ((rdx == -2 & r14 == 8) != 0)
    int64_t rdx_1
    rdx_1.b = *var_38 == 0x64656d6165727473
    goto label_14171f556

if (arg3 == 0 && ((r14 ^ 6) | (rdx ^ 0xfffffffffffffffe)) == 0)
    int64_t rdx_2
    rdx_2.b = ((zx.d(*(var_38 + 4)) ^ 0x6c61) | (0x6d726f6e ^ *var_38)) != 0
label_14171f556:
    int64_t var_40
    rdx = var_40

    if (rdx != 0)
        sub_141777b20((&var_40)[1], rdx, 1)
else if (rdx != -1)
    if (rdx == -2)
        goto label_14171f556

    if (rdx != 0)
        sub_141777b20((&var_48)[1], rdx, 1)

char var_50 = 0
int32_t var_58 = 0x21
int128_t zmm6
int128_t zmm7
int128_t zmm8
sub_14171bf00(zmm6, zmm7, zmm8)
*(arg1 + 0x1738) = 0x21
return arg1