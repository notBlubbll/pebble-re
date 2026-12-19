fn sub_14171bf00() -> int {
    let v0: struct64;  // [bp-0x40]
    let v2: u64;  // rbx
    let v3: u64;  // rdi
    let v4: u64;  // rsi
    let v5: u64;  // r12
    let v6: u64;  // r13
    let v7: u64;  // r14
    let v8: u64;  // r15
    let v10: u128;  // xmm8
    let v11: u128;  // xmm7
    let v12: u128;  // xmm6
    let v13: u64;  // rcx
    let v14: u32;  // r8d

    v0 = struct64 {
        field_0: v2
        padding_8: <UNKNOWN>
        field_16: v3
        field_24: v4
        field_32: v5
        field_40: v6
        field_48: v7
        field_56: v8
    };
    rsp = (&v0 as &u8 - sub_1422a19c0()) as &struct64;
    *((rsp + 13040) as &u128) = v10;
    *((rsp + 13024) as &u128) = v11;
    *((rsp + 13008) as &u128) = v12;
    *((rsp + 336) as &u64) = v13;
    goto (g_142680d6c[v14] + &g_142680d6c[0] as &u8) as i64;
}
