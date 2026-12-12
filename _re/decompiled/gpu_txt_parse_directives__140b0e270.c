// gpu_txt_parse_directives @ 140b0e270

undefined8 * FUN_140b0e270(undefined8 *param_1)

{
  bool bVar1;
  bool bVar2;
  undefined8 uVar3;
  undefined1 uVar4;
  byte bVar5;
  uint uVar6;
  uint uVar7;
  uint uVar8;
  int *piVar9;
  char *pcVar10;
  ulonglong uVar11;
  byte *pbVar12;
  ulonglong uVar13;
  ulonglong uVar14;
  ulonglong uVar15;
  ulonglong uVar16;
  byte *pbVar17;
  undefined8 *puVar18;
  longlong lVar19;
  char cVar20;
  ulonglong uVar21;
  byte bVar22;
  byte *pbStack_c0;
  byte *pbStack_b8;
  byte *pbStack_b0;
  byte *pbStack_a8;
  uint uStack_a0;
  undefined4 uStack_9c;
  undefined8 uStack_98;
  undefined8 uStack_90;
  byte *pbStack_88;
  undefined8 uStack_80;
  ulonglong uStack_78;
  ulonglong uStack_70;
  undefined8 uStack_68;
  undefined2 uStack_60;
  longlong lStack_58;
  uint uStack_4c;
  undefined8 *puStack_48;
  
  uVar6 = FUN_140b14f80();
  FUN_140d52a70(&uStack_98);
  uVar14 = (ulonglong)uStack_90;
  FUN_141de4f50(&pbStack_b8,uStack_90,pbStack_88,&DAT_142137620,7);
  if (uStack_98 != (byte *)0x0) {
    thunk_FUN_141ddd6a0(uVar14,uStack_98,1);
  }
  FUN_141e0caa0(&uStack_98,pbStack_b0,pbStack_a8);
  if (pbStack_b8 != (byte *)0x0) {
    thunk_FUN_141ddd6a0(pbStack_b0,pbStack_b8,1);
  }
  uStack_4c = uVar6;
  puStack_48 = param_1;
  if (uStack_98 == (byte *)0xffffffffffffffff) {
    if ((1 < ((uint)uStack_90 & 3) - 2) && (((ulonglong)uStack_90 & 3) != 0)) {
      pbStack_b0 = (byte *)((longlong)uStack_90 - 1);
      pbStack_b8 = (byte *)CONCAT71(pbStack_b8._1_7_,3);
      FUN_141e62270(&pbStack_b0);
    }
    uVar14 = 1;
    pbVar17 = (byte *)0x0;
    lStack_58 = 0;
  }
  else {
    lStack_58 = (longlong)uStack_98;
    uVar14 = (ulonglong)uStack_90;
    pbVar17 = pbStack_88;
  }
  uStack_a0 = 0;
  uStack_9c = CONCAT22(uStack_9c._2_2_,0xffff);
  pbStack_b8 = (byte *)0x0;
  pbStack_b0 = (byte *)0x1;
  pbStack_a8 = (byte *)0x0;
  pbStack_c0 = (byte *)0x0;
  uVar15 = 0;
  uVar11 = 0;
  do {
    if (pbVar17 < uVar15) {
    }
    else {
      do {
        uVar16 = uVar14 + uVar15;
        if ((longlong)pbVar17 - uVar15 < 0x10) {
          if (pbVar17 == (byte *)uVar15) goto LAB_140b0e470;
          uVar13 = 0;
          while (*(char *)(uVar16 + uVar13) != '\n') {
            uVar13 = uVar13 + 1;
            if ((longlong)pbVar17 - uVar15 == uVar13) goto LAB_140b0e470;
          }
        }
        else {
          uVar13 = uVar16;
          uVar21 = FUN_141e52330(10);
          if ((uVar21 & 1) == 0) {
LAB_140b0e470:
            uVar15 = (ulonglong)pbVar17;
            break;
          }
        }
        uVar21 = uVar13 + uVar15 + 1;
        if ((uVar15 + uVar13 < pbVar17) && (*(char *)(uVar16 + uVar13) == '\n')) {
          bVar1 = false;
          uVar16 = uVar21;
          uVar15 = uVar21;
          goto LAB_140b0e488;
        }
        uVar15 = uVar21;
      } while (uVar21 <= pbVar17);
    }
    bVar1 = true;
    uVar21 = (ulonglong)pbVar17;
    uVar16 = uVar11;
    if (pbVar17 == (byte *)uVar11) break;
LAB_140b0e488:
    pbStack_88 = (byte *)(uVar14 + uVar11);
    uVar11 = uVar21 - uVar11;
    uStack_90 = (byte *)uVar11;
    if ((uVar11 != 0) && (*(char *)((uVar14 - 1) + uVar21) == '\n')) {
      uStack_90 = (byte *)(uVar11 - 1);
      if (uStack_90 == (byte *)0x0) {
        uStack_90 = (byte *)0x0;
      }
      else if (*(char *)((uVar14 - 2) + uVar21) == '\r') {
        uStack_90 = (byte *)(uVar11 - 2);
      }
    }
    uVar11 = (longlong)pbStack_88 + (longlong)uStack_90;
    uStack_98 = (byte *)0x0;
    uStack_68 = 0;
    uStack_60 = 1;
    uStack_80 = (ulonglong)uStack_90;
    uStack_78 = (ulonglong)pbStack_88;
    uStack_70 = uVar11;
    piVar9 = (int *)FUN_140a70fd0(&uStack_98);
    uVar13 = uVar11;
    pcVar10 = (char *)FUN_140a70fd0(&uStack_98);
    if ((pcVar10 != (char *)0x0) && (piVar9 != (int *)0x0)) {
      if (uVar11 == 3) {
        if (*(char *)((longlong)piVar9 + 2) == 'd' && (short)*piVar9 == 0x6162) {
          bVar5 = FUN_140ab7de0();
          bVar22 = 0xff;
          if ((bVar5 != 0xff) && (bVar22 = bVar5, pbStack_c0 != (byte *)0x0)) {
            pbVar12 = (byte *)0x0;
            do {
              bVar22 = 0xff;
              if (pbStack_b0[(longlong)pbVar12] == bVar5) break;
              pbVar12 = pbVar12 + 1;
              bVar22 = bVar5;
            } while (pbStack_c0 != pbVar12);
          }
          if ((ulonglong)((longlong)pbStack_b8 - (longlong)pbStack_c0) < (ulonglong)(bVar22 != 0xff)
             ) {
            FUN_1409628b0(&pbStack_b8,pbStack_c0,(ulonglong)(bVar22 != 0xff),1,1);
            pbStack_c0 = pbStack_a8;
            if (bVar22 != 0xff) goto LAB_140b0e64a;
          }
          else if (bVar22 != 0xff) {
LAB_140b0e64a:
            pbStack_b0[(longlong)pbStack_c0] = bVar22;
            pbStack_c0 = pbStack_c0 + 1;
          }
          pbStack_a8 = pbStack_c0;
        }
        else if (*(char *)((longlong)piVar9 + 2) == 'e' && (short)*piVar9 == 0x7375) {
          uVar4 = FUN_140ab7de0();
          uStack_9c._0_2_ = CONCAT11(uVar4,(undefined1)uStack_9c);
        }
      }
      else if (uVar11 == 6) {
        if ((short)piVar9[1] == 0x676e && *piVar9 == 0x69797274) {
          uVar4 = FUN_140ab7de0();
          uStack_9c = CONCAT31(uStack_9c._1_3_,uVar4);
        }
      }
      else if ((uVar11 == 5) && ((char)piVar9[1] == 'd' && *piVar9 == 0x6c697562)) {
        if (uVar13 == 0) {
          uStack_a0 = 0;
          bVar2 = true;
          goto LAB_140b0e7c9;
        }
        if (uVar13 == 1) {
          cVar20 = *pcVar10;
          uStack_a0 = 0;
          bVar2 = true;
          if ((cVar20 == '+') || (cVar20 == '-')) goto LAB_140b0e7c9;
        }
        else {
          cVar20 = *pcVar10;
        }
        uVar11 = (ulonglong)(cVar20 == '+');
        uVar21 = uVar13 - uVar11;
        pbVar12 = (byte *)(pcVar10 + uVar11);
        if (uVar21 < 9) {
          if (uVar13 == uVar11) {
            uVar7 = 0;
            goto LAB_140b0e7c2;
          }
          uVar7 = *pbVar12 - 0x30;
          uStack_a0 = 0;
          bVar2 = true;
          if (uVar7 < 10) {
            if (uVar21 != 1) {
              if (9 < pbVar12[1] - 0x30) goto LAB_140b0e7c9;
              uVar7 = (pbVar12[1] - 0x30) + uVar7 * 10;
              if (uVar21 != 2) {
                if (9 < pbVar12[2] - 0x30) goto LAB_140b0e7c9;
                uVar7 = (pbVar12[2] - 0x30) + uVar7 * 10;
                if (uVar21 != 3) {
                  if (9 < pbVar12[3] - 0x30) goto LAB_140b0e7c9;
                  uVar7 = (pbVar12[3] - 0x30) + uVar7 * 10;
                  if (uVar21 != 4) {
                    if (9 < pbVar12[4] - 0x30) goto LAB_140b0e7c9;
                    uVar7 = (pbVar12[4] - 0x30) + uVar7 * 10;
                    if (uVar21 != 5) {
                      if (9 < pbVar12[5] - 0x30) goto LAB_140b0e7c9;
                      uVar7 = (pbVar12[5] - 0x30) + uVar7 * 10;
                      if (uVar21 != 6) {
                        if (9 < pbVar12[6] - 0x30) goto LAB_140b0e7c9;
                        uVar7 = (pbVar12[6] - 0x30) + uVar7 * 10;
                        if (uVar21 != 7) {
                          if (9 < pbVar12[7] - 0x30) goto LAB_140b0e7c9;
                          uVar7 = (pbVar12[7] - 0x30) + uVar7 * 10;
                        }
                      }
                    }
                  }
                }
              }
            }
            goto LAB_140b0e7c2;
          }
        }
        else {
          uVar21 = 0;
          lVar19 = 0;
          do {
            uVar6 = (uint)(uVar21 * 10);
            if ((int)(uVar21 * 10 >> 0x20) != 0) {
              uStack_a0 = 0;
              bVar2 = true;
              goto LAB_140b0e7c9;
            }
            uVar8 = pbVar12[lVar19] - 0x30;
            if (9 < uVar8) {
              uStack_a0 = 0;
              bVar2 = true;
              goto LAB_140b0e7c9;
            }
            uVar7 = uVar8 + uVar6;
            uVar21 = (ulonglong)uVar7;
            if (CARRY4(uVar8,uVar6)) {
              uStack_a0 = 0;
              bVar2 = true;
              goto LAB_140b0e7c9;
            }
            lVar19 = lVar19 + 1;
          } while (lVar19 != uVar13 - uVar11);
LAB_140b0e7c2:
          uStack_a0 = uVar7;
          bVar2 = false;
        }
LAB_140b0e7c9:
        if (bVar2) {
          uStack_a0 = 0;
        }
      }
    }
    uVar11 = uVar16;
  } while (!bVar1);
  puVar18 = puStack_48;
  pbVar17 = pbStack_a8;
  pbStack_88 = pbStack_a8;
  uStack_80 = CONCAT44(uStack_9c,uStack_a0);
  uVar3 = uStack_80;
  uStack_98 = pbStack_b8;
  uStack_90 = pbStack_b0;
  if (uStack_a0 == uStack_4c) {
    uStack_80._4_1_ = (byte)uStack_9c;
    bVar22 = uStack_80._4_1_;
    uStack_80._5_3_ = (undefined3)((uint)uStack_9c >> 8);
    uStack_80._0_5_ = CONCAT14(0xff,uStack_a0);
    if (bVar22 != 0xff) {
      if (pbStack_a8 != (byte *)0x0) {
        pbVar12 = (byte *)0x0;
        do {
          if (pbStack_b0[(longlong)pbVar12] == bVar22) goto LAB_140b0e8d0;
          pbVar12 = pbVar12 + 1;
        } while (pbStack_a8 != pbVar12);
      }
      if (pbStack_a8 == pbStack_b8) {
        FUN_1409aad40(&uStack_98);
      }
      uStack_90[(longlong)pbVar17] = bVar22;
      pbStack_88 = pbVar17 + 1;
    }
LAB_140b0e8d0:
    puStack_48[2] = pbStack_88;
    *(undefined4 *)(puStack_48 + 3) = (undefined4)uStack_80;
    *(byte *)((longlong)puStack_48 + 0x1c) = uStack_80._4_1_;
    *(undefined2 *)((longlong)puStack_48 + 0x1d) = uStack_80._5_2_;
    *(undefined1 *)((longlong)puStack_48 + 0x1f) = uStack_80._7_1_;
    *(undefined4 *)puStack_48 = (undefined4)uStack_98;
    *(undefined4 *)((longlong)puStack_48 + 4) = uStack_98._4_4_;
    *(undefined4 *)(puStack_48 + 1) = (undefined4)uStack_90;
    *(undefined4 *)((longlong)puStack_48 + 0xc) = uStack_90._4_4_;
    puVar18 = puStack_48;
  }
  else {
    uStack_80._5_1_ = (undefined1)((uint)uStack_9c >> 8);
    *(uint *)(puStack_48 + 3) = uStack_4c;
    *(undefined1 *)((longlong)puStack_48 + 0x1c) = 0xff;
    *puStack_48 = 0;
    puStack_48[1] = 1;
    puStack_48[2] = 0;
    *(undefined1 *)((longlong)puStack_48 + 0x1d) = uStack_80._5_1_;
    uStack_80 = uVar3;
    if (pbStack_b8 != (byte *)0x0) {
      thunk_FUN_141ddd6a0(pbStack_b0,pbStack_b8,1);
    }
  }
  if (lStack_58 != 0) {
    thunk_FUN_141ddd6a0(uVar14,lStack_58,1);
  }
  return puVar18;
}