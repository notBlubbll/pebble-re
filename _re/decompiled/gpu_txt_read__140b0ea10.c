// gpu_txt_read @ 140b0ea10

void FUN_140b0ea10(longlong param_1)

{
  longlong lVar1;
  longlong lVar2;
  code *pcVar3;
  ulonglong uVar4;
  longlong lVar5;
  longlong lVar6;
  longlong lVar7;
  longlong lStack_c0;
  code *pcStack_b8;
  ulonglong uStack_b0;
  longlong lStack_a0;
  longlong lStack_98;
  longlong lStack_90;
  undefined8 uStack_88;
  ulonglong uStack_80;
  undefined8 *puStack_78;
  undefined8 *puStack_70;
  longlong lStack_68;
  undefined1 uStack_60;
  undefined7 uStack_5f;
  undefined8 uStack_58;
  undefined8 uStack_50;
  
  FUN_140d52a70(&lStack_c0);
  pcVar3 = pcStack_b8;
  uStack_60 = 1;
  uVar4 = FUN_141df1d00(&uStack_60,pcStack_b8,uStack_b0);
  if (lStack_c0 != 0) {
    thunk_FUN_141ddd6a0(pcVar3,lStack_c0,1);
  }
  if (((uVar4 != 0) && (1 < ((uint)uVar4 & 3) - 2)) && ((uVar4 & 3) != 0)) {
    pcStack_b8 = (code *)(uVar4 - 1);
    lStack_c0 = CONCAT71(lStack_c0._1_7_,3);
    FUN_141e62270(&pcStack_b8);
  }
  FUN_140d52a70(&lStack_c0);
  pcVar3 = pcStack_b8;
  FUN_141de4f50(&uStack_60,pcStack_b8,uStack_b0,&DAT_142137620,7);
  if (lStack_c0 != 0) {
    thunk_FUN_141ddd6a0(pcVar3,lStack_c0,1);
  }
  lStack_c0 = param_1 + 0x18;
  pcStack_b8 = FUN_141e5ee70;
  FUN_141e43fd0(&lStack_a0,&DAT_1421360e8,&lStack_c0);
  uVar4 = (ulonglong)*(byte *)(param_1 + 0x1d);
  if (uVar4 != 0xff) {
    uStack_88 = *(undefined8 *)(&DAT_14213b2d0 + uVar4 * 8);
    uStack_80 = (ulonglong)(byte)(&DAT_14213b2f8)[uVar4];
    puStack_78 = &uStack_88;
    puStack_70 = &DAT_140b25670;
    FUN_141e43fd0(&lStack_c0,&DAT_1421360f3,&puStack_78);
    uVar4 = uStack_b0;
    pcVar3 = pcStack_b8;
    lVar6 = lStack_c0;
    if ((ulonglong)(lStack_a0 - lStack_90) < uStack_b0) {
      FUN_1409628b0(&lStack_a0,lStack_90,uStack_b0,1,1);
LAB_140b0eb98:
      memcpy(lStack_98 + lStack_90,pcVar3,uVar4);
    }
    else if (uStack_b0 != 0) goto LAB_140b0eb98;
    lStack_90 = lStack_90 + uVar4;
    if (lVar6 != 0) {
      thunk_FUN_141ddd6a0(pcVar3,lVar6,1);
    }
  }
  lVar6 = *(longlong *)(param_1 + 0x10);
  lStack_68 = param_1;
  if (lVar6 != 0) {
    lVar1 = *(longlong *)(param_1 + 8);
    lVar5 = 0;
    do {
      uVar4 = (ulonglong)*(byte *)(lVar1 + lVar5);
      uStack_88 = *(undefined8 *)(&DAT_14213b2d0 + uVar4 * 8);
      uStack_80 = (ulonglong)(byte)(&DAT_14213b2f8)[uVar4];
      puStack_78 = &uStack_88;
      puStack_70 = &DAT_140b25670;
      FUN_141e43fd0(&lStack_c0,&DAT_1421360fc,&puStack_78);
      uVar4 = uStack_b0;
      pcVar3 = pcStack_b8;
      lVar2 = lStack_c0;
      if ((ulonglong)(lStack_a0 - lStack_90) < uStack_b0) {
        FUN_1409628b0(&lStack_a0,lStack_90,uStack_b0,1,1);
LAB_140b0ec80:
        lVar7 = lStack_90;
        memcpy(lStack_98 + lStack_90,pcVar3,uVar4);
      }
      else {
        lVar7 = lStack_90;
        if (uStack_b0 != 0) goto LAB_140b0ec80;
      }
      lStack_90 = lVar7 + uVar4;
      if (lVar2 != 0) {
        thunk_FUN_141ddd6a0(pcVar3,lVar2,1);
      }
      lVar5 = lVar5 + 1;
    } while (lVar6 != lVar5);
  }
  uVar4 = (ulonglong)*(byte *)(lStack_68 + 0x1c);
  if (uVar4 == 0xff) {
    lVar6 = lStack_90;
    goto LAB_140b0eda1;
  }
  uStack_88 = *(undefined8 *)(&DAT_14213b2d0 + uVar4 * 8);
  uStack_80 = (ulonglong)(byte)(&DAT_14213b2f8)[uVar4];
  puStack_78 = &uStack_88;
  puStack_70 = &DAT_140b25670;
  FUN_141e43fd0(&lStack_c0,&DAT_142136105,&puStack_78);
  pcVar3 = pcStack_b8;
  lVar1 = lStack_c0;
  if ((ulonglong)(lStack_a0 - lStack_90) < uStack_b0) {
    FUN_1409628b0(&lStack_a0,lStack_90,uStack_b0,1,1);
LAB_140b0ed6e:
    lVar5 = lStack_90;
    memcpy(lStack_98 + lStack_90,pcVar3,uStack_b0);
  }
  else {
    lVar5 = lStack_90;
    if (uStack_b0 != 0) goto LAB_140b0ed6e;
  }
  lVar6 = lVar5 + uStack_b0;
  if (lVar1 != 0) {
    thunk_FUN_141ddd6a0(pcVar3,lVar1,1);
  }
LAB_140b0eda1:
  uVar4 = FUN_141e0ce60(uStack_58,uStack_50,lStack_98,lVar6);
  if (lStack_a0 != 0) {
    thunk_FUN_141ddd6a0(lStack_98,lStack_a0,1);
  }
  if (CONCAT71(uStack_5f,uStack_60) != 0) {
    thunk_FUN_141ddd6a0(uStack_58,CONCAT71(uStack_5f,uStack_60),1);
  }
  if (((uVar4 != 0) && (1 < ((uint)uVar4 & 3) - 2)) && ((uVar4 & 3) != 0)) {
    pcStack_b8 = (code *)(uVar4 - 1);
    lStack_c0 = CONCAT71(lStack_c0._1_7_,3);
    FUN_141e62270(&pcStack_b8);
  }
  return;
}