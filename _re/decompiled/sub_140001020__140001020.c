// sub_140001020 @ 0x140001020  (C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe)
TEB* gsbase
void* StackBase = gsbase->NtTib.Self->NtTib.StackBase
int32_t r14

while (true)
    int64_t rax_1 = 0
    bool z_1
    
    if (0 == data_1426bd440)
        data_1426bd440 = StackBase
        z_1 = true
    else
        rax_1 = data_1426bd440
        z_1 = false
    
    if (z_1)
        r14 = 0
        break
    
    if (StackBase == rax_1)
        r14 = 1
        break
    
    Sleep(0x3e8)

if (data_1426bd448 != 1)
    int32_t result
    
    if (data_1426bd448 == 0)
        data_1426bd448 = 1
        sub_141e656c8(sub_141e656a8(2), 0, 4, 0)
        
        if (sub_141e656f0(sub_140001010) == 0)
            sub_141e65ea0()
            data_1426bd4d0 = SetUnhandledExceptionFilter(sub_141e66430)
            sub_141e65728(sub_140001000, 0x1426bd4d0)
            sub_141e668a0()
            data_1426bd478 = 1
            data_1426bd474 = 1
            data_1426bd470 = 1
            int32_t rsi
            rsi.b = false
            data_1426bd008 = rsi
            
            if (data_1426bd490 == 0)
                sub_141e65720(1)
                goto label_140001243
            
            while (true)
                sub_141e65720(2)
            label_140001243:
                int32_t* rax_7 = sub_141e656b8()
                *rax_7 = data_1426bd4c0
                int32_t* rax_8 = sub_141e656b0()
                *rax_8 = data_1426bd480
                
                if (sub_141e65b10() s>= 0)
                    if (data_141efe220 == 1)
                        sub_141e66280(sub_141e65bd0)
                    
                    if (data_141efe240 == 0xffffffff)
                        sub_141e658f0(0xffffffff)
                    
                    if (sub_141e65718(0x1424a2350, 0x1424a2358) != 0)
                        goto label_140001401
                    
                    int32_t var_4c = data_1426bd460
                    
                    if (sub_141e65630(&data_1426bd020, &data_1426bd018, &data_1426bd010, zx.q(data_1426bd450), &var_4c) s>= 0)
                        uint64_t rbp_1 = zx.q(data_1426bd020)
                        int64_t* rax_13 = sub_141e65900(sx.q((rbp_1 + 1).d) << 3)
                        int64_t* r13_1 = rax_13
                        
                        if (rax_13 != 0)
                            if (rbp_1.d s<= 0)
                            label_140001385:
                                *rax_13 = 0
                                data_1426bd018 = r13_1
                                sub_141e65710(0x1424a2338, 0x1424a2348)
                                sub_141e65af0()
                                data_1426bd448 = 2
                                break
                            
                            int64_t r15_1 = data_1426bd018
                            int64_t rsi_1 = 1
                        label_140001343:
                            int64_t rdi_1 = sub_141e65698(*(r15_1 + (rsi_1 << 3) - 8)) + 1
                            int64_t rax_15 = sub_141e65900(rdi_1)
                            r13_1[rsi_1 - 1] = rax_15
                            
                            if (rax_15 != 0)
                                sub_141e65750(rax_15, *(r15_1 + (rsi_1 << 3) - 8), rdi_1)
                                
                                if (rbp_1 != rsi_1)
                                    rsi_1 += 1
                                    goto label_140001343
                                
                                rax_13 = &r13_1[rbp_1]
                                goto label_140001385
                
                sub_141e65600(8)
            
            goto label_140001098
        
        sub_141e65730()
    label_140001401:
        result = sub_141e65600(0xa)
    else
        data_1426bd004 = 1
    label_140001098:
        
        if (r14 == 0)
            data_1426bd440
            data_1426bd440 = 0
        
        _TLS_Entry_0(0, 2, 0)
        int64_t* rax_2 = sub_141e655f0()
        uint64_t rcx_1 = zx.q(data_1426bd020)
        *rax_2 = data_1426bd010
        result = sub_140b349c0(rcx_1, data_1426bd018)
        int32_t rcx_2 = data_1426bd008
        
        if (rcx_2 != 0)
            int32_t rdx_2 = data_1426bd004
            
            if (rdx_2 != 0)
                return result
            
            sub_141e656e0(rcx_2, rdx_2)
            return result
    
    sub_141e65738(zx.q(result))

sub_141e65600(0x1f)
return _start() __tailcall