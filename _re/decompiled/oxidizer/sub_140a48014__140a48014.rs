fn sub_140a48014(a0: i64, a1: i64, a2: i64, a3: i64, a4: i64, a5: i64, a6: i64, a7: i64, a8: i8, a9: i64, a10: i64, a11: i64, a12: i64, a13: i64, a14: i64, a15: i64, a16: i64, a17: i64, a18: i64, a19: i64, a20: i64, a21: i64, a22: i8, a23: i8, a24: i64, a25: i0, a26: i64, a27: i64, a28: i64, a29: i64, a30: i64, a31: i8, a31: i8, a32: i64, a33: i64, a34: i64, a35: i64, a36: i64, a37: i64, a38: i64) -> i64 {
    let v1: i8;  // [bp+0x48]
    let v2: u8;  // [bp+0x49]
    let v3: i8;  // [bp+0xc0]
    let v4: u248;  // [bp+0xc1]
    let v5: u64;  // [bp+0x100]
    let v6: u64;  // [bp+0x148]
    let v7: u8;  // [bp+0x170]
    let v8: u64;  // rbx
    let v9: &st_140a48014_0;  // r14
    let v10: &st_140a48014_9;  // r14
    let v11: &st_140a48014_9;  // r14
    let v12: i64;  // rbx
    let v13: u64;  // r13
    let v15: u64;  // r14
    let v16: i64;  // rbx
    let v17: u64;  // rcx
    let v18: u64;  // r12
    let v19: u64;  // rcx
    let v20: u64;  // rax
    let v21: u8;  // r8b
    let v22: &st_140a48014_1;  // rsi
    let v23: u64;  // rax
    let v24: u64;  // rdi

    if a31 == 0xff {
        v3 = 0xff;
        if a23 == 0xff {
            a28 = v11;
            v5 = v13;
            a18 = v24;
            a19 = a7;
            sub_14228da70("MapAccess::next_value called before next_key", "/deps/registry/src/index.crates.io-1949cf8c6b5b557f/serde-1.0.229/src/private/de.rs");
            __unsupported_jumpkind_Ijk_NoDecode();
        }
        a13 = struct17 {
            field_0: a23
            field_1: v4 as u128
        };
        sub_140abeaa0(&a8, &a13);
        if a8 != 1 {
            a31 = v2;
            if v8 {
                v10 = &v9->field_40;
                if v9->field_0 != 0xff {
                    goto LABEL_0x140a47c40;
                }
                v11 = v10;
            }
            if !(a32 as char) {
                a34 = 1;
            }
            v12 = a7;
            a28 = v11;
            v5 = v13;
            a18 = CONCAT(v12, v24);
            if v24 != -0x1 {
                v15 = a18;
                v16 = a18 >> 64;
                v17 = 0;
                if v18 == 2 {
                    v19 = v17;
                }
                if !a22 {
                    v1 = "revision";
                    a13 = struct16 {
                        field_0: &v1 as u64
                        field_8: &g_140fb4180
                    };
                    v20 = sub_14165cde0(&g_142689b06, &a13);
                } else if a12 == 2 {
                    v1 = "editable";
                    a13 = struct16 {
                        field_0: &v1 as u64
                        field_8: &g_140fb4180
                    };
                    v20 = sub_14165cde0(&g_142689b06, &a13);
                } else {
                    v21 = a31;
                    if v21 == 0xff {
                        v21 = 0;
                    }
                    v22->field_10 = *(&a20 as &i128);
                    *(&v22->field_4 as &u128) = a18;
                    v22->field_0 = 4;
                    v22->field_1 = v21;
                    (&v22->field_1)[1] = a12 as i8;
                    *(&(&v22->field_1)[3] as &i32) = a34 as i32;
                    v22->field_2 = v6;
                    *(&v22->field_20 as &u64) = v19;
                    *((&v22->field_20 as &char + 8) as &long long) = a33;
                    sub_1422a29e0();
                    v23 = sub_140b17170(&v3);
                    if !v23 {
                        return v22;
                    }
                    v22->field_2 = v23;
                    v22->field_0 = 0xff;
                    sub_1409b3bb0(&v7);
                    return v22;
                }
                v22->field_2 = v20;
                v22->field_0 = 0xff;
                if (!v15 || v15 != 1) && v16 {
                    sub_141777b20(a20, v16, 1);
                }
                a23 = v3;
                goto LABEL_140a483eb;
            } else {
                v1 = "realm";
                a13 = &v1;
                a14 = &g_140fb4180;
                *(&v22->field_2 as &long long) = sub_14165cde0(&g_142689b06, &a13);
                v22->field_0 = 0xff;
                v24 = -0x1;
                a23 = v3;
            }
        } else {
            *(&v22->field_2 as &long long) = a9;
            v22->field_0 = 0xff;
            v12 = a7;
            a23 = v3;
        }
    } else {
        a28 = v11;
        v5 = v13;
        a18 = v24;
        v12 = a7;
        a19 = v12;
        v1 = "home_size";
        a13 = &v1;
        a14 = &g_140fb4180;
        *(&v22->field_2 as &long long) = sub_14165cde0(&g_142689b82, &a13);
        v22->field_0 = 0xff;
        v3 = a23;
    }
    v3 = a23;
    if v24 != -0x1 {
        if v24 {
            v3 = a23;
            if v24 == 1 {
                goto LABEL_140a483eb;
            }
        }
        v3 = a23;
        if v12 {
            sub_141777b20(a20, v12, 1);
            v3 = a23;
        }
    }
LABEL_140a483eb:
    sub_140c10620(&a27);
    if v3 == 0xff {
        return v22;
    }
    sub_1409b3040(&v3);
    return v22;
}
