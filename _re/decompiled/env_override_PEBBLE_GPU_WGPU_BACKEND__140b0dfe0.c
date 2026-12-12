// env_override_PEBBLE_GPU_WGPU_BACKEND @ 140b0dfe0

char FUN_140b0dfe0(void)

{
  longlong lVar1;
  undefined8 uVar2;
  char cVar3;
  longlong lStack_38;
  longlong lStack_30;
  undefined8 uStack_28;
  undefined8 uStack_20;
  
  FUN_141e0d010(&lStack_38,&DAT_142137303,10);
  uVar2 = uStack_28;
  lVar1 = lStack_30;
  if (lStack_38 == -2) {
    if (lStack_30 != -1) {
      cVar3 = FUN_140ab7de0(uStack_28,uStack_20);
      if (lVar1 != 0) {
        thunk_FUN_141ddd6a0(uVar2,lVar1,1);
      }
      if (cVar3 != -1) {
        return cVar3;
      }
    }
  }
  else if ((lStack_38 != -1) && (lStack_38 != 0)) {
    thunk_FUN_141ddd6a0(lStack_30,lStack_38,1);
  }
  FUN_141e0d010(&lStack_38,&DAT_14213730d,0xc);
  if (lStack_38 == -2) {
    if (lStack_30 != -1) {
      cVar3 = FUN_140ab7de0(uStack_28,uStack_20);
      if (lStack_30 != 0) {
        thunk_FUN_141ddd6a0(uStack_28,lStack_30,1);
      }
      if (cVar3 != -1) {
        return cVar3;
      }
    }
  }
  else if ((lStack_38 != -1) && (lStack_38 != 0)) {
    thunk_FUN_141ddd6a0(lStack_30,lStack_38,1);
  }
  return -1;
}