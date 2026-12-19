fn sub_14171f4e0(a1: i64, a2: i64) -> struct4 {
    let a0: &struct4;  // rcx
    let v0: i64;  // [bp-0x58]
    let v1: i64;  // [bp-0x50]
    let v2: u8;  // [bp-0x48]
    let v4: &st_14171f4e0_0;  // [bp-0x30]
    let v6: &st_14171f4e0_0;  // r14
    let v7: u64;  // rdx
    let v8: *u8;  // rax
    let v9: u32;  // ebx

    v6 = &v2;
    sub_14224a2a0(&v2, "PEBBLE_LAYOUT");
    v7 = v2;
    if v7 == -0x2 {
        v6 = v4;
    }
    v8 = (v2 >> 128) as u64;
    if (v6 == 8 & v7 == -0x2) {
        v9 = (a2 ? (*(v8 as &i64) == 7234308641521824883) * 2 + 1 : 3);
    } else {
        v9 = 1;
        if !a2 {
            v9 = 3;
            if (v6 ^ 6) || (v7 ^ -0x2) {
                goto LABEL_14171f5e8;
            }
            v9 = ((v8[4] as i16 ^ 27745) || (1836216174 ^ *(v8 as &i32))) * 3;
        } else {
LABEL_14171f5e8:
            if v7 == -0x1 {
                v1 = _INSERT(0, 0, 0);
                v0 = _INSERT(0, 0, 33);
                sub_14171bf00(a0, a1, v9, 0, v0, v1);
                a0[1486].field_5944 = 33;
                return a0;
            } else if v7 != -0x2 {
                if v7 {
                    sub_141777b20(*((&v2 as &char + 8) as &i64));
                    v1 = _INSERT(0, 0, 0);
                    v0 = _INSERT(0, 0, 33);
                    sub_14171bf00(a0, a1, v9, 0, v0, v1);
                    a0[1486].field_5944 = 33;
                } else {
                    v1 = _INSERT(0, 0, 0);
                    v0 = _INSERT(0, 0, 33);
                    sub_14171bf00(a0, a1, v9, 0, v0, v1);
                    a0[1486].field_5944 = 33;
                }
                return a0;
            }
        }
    }
    if (v2 >> 64) as u64 {
        sub_141777b20(*((&v2 as &char + 16) as &i64));
        v1 = _INSERT(0, 0, 0);
        v0 = _INSERT(0, 0, 33);
        sub_14171bf00(a0, a1, v9, 0, v0, v1);
        a0[1486].field_5944 = 33;
    } else {
        v1 = _INSERT(0, 0, 0);
        v0 = _INSERT(0, 0, 33);
        sub_14171bf00(a0, a1, v9, 0, v0, v1);
        a0[1486].field_5944 = 33;
    }
    return a0;
}
