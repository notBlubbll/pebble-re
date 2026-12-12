// backend_word_to_enum @ 140ab7de0

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

ulonglong FUN_140ab7de0(undefined8 param_1,ulonglong param_2)

{
  byte *pbVar1;
  byte *pbVar2;
  ulonglong uVar3;
  code *pcVar4;
  byte bVar5;
  byte bVar6;
  byte bVar7;
  byte bVar8;
  byte bVar9;
  byte bVar10;
  byte bVar11;
  byte bVar12;
  byte bVar13;
  byte bVar14;
  byte bVar15;
  byte bVar16;
  byte bVar17;
  byte bVar18;
  byte bVar19;
  byte bVar20;
  byte bVar21;
  byte bVar22;
  byte bVar23;
  byte bVar24;
  byte bVar25;
  byte bVar26;
  byte bVar27;
  byte bVar28;
  byte bVar29;
  byte bVar30;
  byte bVar31;
  byte bVar32;
  byte bVar33;
  byte bVar34;
  byte bVar35;
  undefined1 auVar36 [16];
  byte bVar37;
  byte bVar38;
  byte bVar39;
  byte bVar40;
  byte bVar41;
  byte bVar42;
  byte bVar43;
  byte bVar44;
  byte bVar45;
  byte bVar46;
  byte bVar47;
  byte bVar48;
  byte bVar49;
  byte bVar50;
  byte bVar51;
  byte bVar52;
  byte bVar53;
  byte bVar54;
  byte bVar55;
  byte bVar56;
  byte bVar57;
  byte bVar58;
  byte bVar59;
  byte bVar60;
  ulonglong uVar61;
  longlong lVar62;
  ulonglong *puVar63;
  uint uVar64;
  ulonglong *puVar65;
  uint uVar66;
  ulonglong uVar67;
  undefined8 uVar68;
  undefined8 unaff_RDI;
  undefined7 uVar69;
  int iVar70;
  ulonglong uVar71;
  byte bVar72;
  byte bVar73;
  byte bVar74;
  byte bVar75;
  byte bVar76;
  byte bVar77;
  byte bVar78;
  byte bVar79;
  byte bVar80;
  byte bVar81;
  byte bVar82;
  byte bVar83;
  byte bVar84;
  byte bVar85;
  byte bVar86;
  byte bVar87;
  byte bVar88;
  byte bVar89;
  byte bVar90;
  byte bVar91;
  byte bVar92;
  byte bVar93;
  byte bVar94;
  byte bVar95;
  byte bVar96;
  byte bVar97;
  byte bVar98;
  byte bVar99;
  byte bVar100;
  byte bVar101;
  byte bVar102;
  byte bVar103;
  byte bVar104;
  byte bVar105;
  byte bVar106;
  byte bVar107;
  byte bVar108;
  byte bVar109;
  byte bVar110;
  byte bVar111;
  
  lVar62 = FUN_140a23db0();
  if ((longlong)param_2 < 0) {
    uVar68 = 0;
LAB_140ab7e04:
    FUN_141e43ddf(uVar68,param_2);
                    /* WARNING: Does not return */
    pcVar4 = (code *)invalidInstructionException();
    (*pcVar4)();
  }
  if (param_2 == 0) {
    uVar71 = CONCAT71((int7)((ulonglong)unaff_RDI >> 8),0xff);
    goto LAB_140ab813a;
  }
  FUN_14133abd0();
  uVar68 = 1;
  puVar63 = (ulonglong *)thunk_FUN_141ddd630(param_2);
  bVar60 = UNK_14212837f;
  bVar59 = UNK_14212837e;
  bVar58 = UNK_14212837d;
  bVar57 = UNK_14212837c;
  bVar56 = UNK_14212837b;
  bVar55 = UNK_14212837a;
  bVar54 = UNK_142128379;
  bVar53 = UNK_142128378;
  bVar52 = UNK_142128377;
  bVar51 = UNK_142128376;
  bVar50 = UNK_142128375;
  bVar49 = UNK_142128374;
  bVar48 = UNK_142128373;
  bVar47 = UNK_142128372;
  bVar46 = UNK_142128371;
  bVar45 = DAT_142128370;
  bVar79 = UNK_14212836f;
  bVar78 = UNK_14212836e;
  bVar77 = UNK_14212836d;
  bVar76 = UNK_14212836c;
  bVar75 = UNK_14212836b;
  bVar74 = UNK_14212836a;
  bVar73 = UNK_142128369;
  bVar72 = UNK_142128368;
  bVar44 = UNK_142128367;
  bVar43 = UNK_142128366;
  bVar42 = UNK_142128365;
  bVar41 = UNK_142128364;
  bVar40 = UNK_142128363;
  bVar39 = UNK_142128362;
  bVar38 = UNK_142128361;
  bVar37 = DAT_142128360;
  auVar36 = _DAT_142128350;
  if (puVar63 == (ulonglong *)0x0) goto LAB_140ab7e04;
  if (param_2 < 8) {
    uVar67 = 0;
LAB_140ab7f53:
    do {
      *(byte *)((longlong)puVar63 + uVar67) =
           ((byte)(*(byte *)(lVar62 + uVar67) + 0xbf) < 0x1a) << 5 | *(byte *)(lVar62 + uVar67);
      uVar67 = uVar67 + 1;
LAB_140ab7f72:
    } while (param_2 != uVar67);
  }
  else {
    if (param_2 < 0x20) {
      uVar71 = 0;
LAB_140ab7ef9:
      uVar61 = _DAT_1421283a0;
      bVar44 = UNK_142128397;
      bVar43 = UNK_142128396;
      bVar42 = UNK_142128395;
      bVar41 = UNK_142128394;
      bVar40 = UNK_142128393;
      bVar39 = UNK_142128392;
      bVar38 = UNK_142128391;
      bVar37 = DAT_142128390;
      auVar36 = _DAT_142128380;
      uVar67 = param_2 & 0x7ffffffffffffff8;
      do {
        uVar3 = *(ulonglong *)(lVar62 + uVar71);
        bVar72 = (char)uVar3 + auVar36[0];
        bVar73 = (char)(uVar3 >> 8) + auVar36[1];
        bVar74 = (char)(uVar3 >> 0x10) + auVar36[2];
        bVar75 = (char)(uVar3 >> 0x18) + auVar36[3];
        bVar76 = (char)(uVar3 >> 0x20) + auVar36[4];
        bVar77 = (char)(uVar3 >> 0x28) + auVar36[5];
        bVar78 = (char)(uVar3 >> 0x30) + auVar36[6];
        bVar79 = (char)(uVar3 >> 0x38) + auVar36[7];
        *(ulonglong *)((longlong)puVar63 + uVar71) =
             ~CONCAT17(-((byte)((bVar79 < bVar44) * bVar44 | (bVar79 >= bVar44) * bVar79) == bVar79)
                       ,CONCAT16(-((byte)((bVar78 < bVar43) * bVar43 | (bVar78 >= bVar43) * bVar78)
                                  == bVar78),
                                 CONCAT15(-((byte)((bVar77 < bVar42) * bVar42 |
                                                  (bVar77 >= bVar42) * bVar77) == bVar77),
                                          CONCAT14(-((byte)((bVar76 < bVar41) * bVar41 |
                                                           (bVar76 >= bVar41) * bVar76) == bVar76),
                                                   CONCAT13(-((byte)((bVar75 < bVar40) * bVar40 |
                                                                    (bVar75 >= bVar40) * bVar75) ==
                                                             bVar75),CONCAT12(-((byte)((bVar74 < 
                                                  bVar39) * bVar39 | (bVar74 >= bVar39) * bVar74) ==
                                                  bVar74),CONCAT11(-((byte)((bVar73 < bVar38) *
                                                                            bVar38 | (bVar73 >=
                                                                                     bVar38) * 
                                                  bVar73) == bVar73),
                                                  -((byte)((bVar72 < bVar37) * bVar37 |
                                                          (bVar72 >= bVar37) * bVar72) == bVar72))))
                                                  )))) & uVar61 | uVar3;
        uVar71 = uVar71 + 8;
        if (uVar67 == uVar71) goto LAB_140ab7f72;
      } while( true );
    }
    uVar67 = param_2 & 0x7fffffffffffffe0;
    uVar71 = 0;
    do {
      pbVar1 = (byte *)(lVar62 + uVar71);
      bVar5 = pbVar1[1];
      bVar6 = pbVar1[2];
      bVar7 = pbVar1[3];
      bVar8 = pbVar1[4];
      bVar9 = pbVar1[5];
      bVar10 = pbVar1[6];
      bVar11 = pbVar1[7];
      bVar12 = pbVar1[8];
      bVar13 = pbVar1[9];
      bVar14 = pbVar1[10];
      bVar15 = pbVar1[0xb];
      bVar16 = pbVar1[0xc];
      bVar17 = pbVar1[0xd];
      bVar18 = pbVar1[0xe];
      bVar19 = pbVar1[0xf];
      pbVar2 = (byte *)(lVar62 + 0x10 + uVar71);
      bVar20 = *pbVar2;
      bVar21 = pbVar2[1];
      bVar22 = pbVar2[2];
      bVar23 = pbVar2[3];
      bVar24 = pbVar2[4];
      bVar25 = pbVar2[5];
      bVar26 = pbVar2[6];
      bVar27 = pbVar2[7];
      bVar28 = pbVar2[8];
      bVar29 = pbVar2[9];
      bVar30 = pbVar2[10];
      bVar31 = pbVar2[0xb];
      bVar32 = pbVar2[0xc];
      bVar33 = pbVar2[0xd];
      bVar34 = pbVar2[0xe];
      bVar35 = pbVar2[0xf];
      bVar80 = *pbVar1 + auVar36[0];
      bVar81 = bVar5 + auVar36[1];
      bVar82 = bVar6 + auVar36[2];
      bVar83 = bVar7 + auVar36[3];
      bVar84 = bVar8 + auVar36[4];
      bVar85 = bVar9 + auVar36[5];
      bVar86 = bVar10 + auVar36[6];
      bVar87 = bVar11 + auVar36[7];
      bVar88 = bVar12 + auVar36[8];
      bVar89 = bVar13 + auVar36[9];
      bVar90 = bVar14 + auVar36[10];
      bVar91 = bVar15 + auVar36[0xb];
      bVar92 = bVar16 + auVar36[0xc];
      bVar93 = bVar17 + auVar36[0xd];
      bVar94 = bVar18 + auVar36[0xe];
      bVar95 = bVar19 + auVar36[0xf];
      bVar96 = bVar20 + auVar36[0];
      bVar97 = bVar21 + auVar36[1];
      bVar98 = bVar22 + auVar36[2];
      bVar99 = bVar23 + auVar36[3];
      bVar100 = bVar24 + auVar36[4];
      bVar101 = bVar25 + auVar36[5];
      bVar102 = bVar26 + auVar36[6];
      bVar103 = bVar27 + auVar36[7];
      bVar104 = bVar28 + auVar36[8];
      bVar105 = bVar29 + auVar36[9];
      bVar106 = bVar30 + auVar36[10];
      bVar107 = bVar31 + auVar36[0xb];
      bVar108 = bVar32 + auVar36[0xc];
      bVar109 = bVar33 + auVar36[0xd];
      bVar110 = bVar34 + auVar36[0xe];
      bVar111 = bVar35 + auVar36[0xf];
      pbVar2 = (byte *)((longlong)puVar63 + uVar71);
      *pbVar2 = -((byte)((bVar37 < bVar80) * bVar37 | (bVar37 >= bVar80) * bVar80) == bVar80) &
                bVar45 | *pbVar1;
      pbVar2[1] = -((byte)((bVar38 < bVar81) * bVar38 | (bVar38 >= bVar81) * bVar81) == bVar81) &
                  bVar46 | bVar5;
      pbVar2[2] = -((byte)((bVar39 < bVar82) * bVar39 | (bVar39 >= bVar82) * bVar82) == bVar82) &
                  bVar47 | bVar6;
      pbVar2[3] = -((byte)((bVar40 < bVar83) * bVar40 | (bVar40 >= bVar83) * bVar83) == bVar83) &
                  bVar48 | bVar7;
      pbVar2[4] = -((byte)((bVar41 < bVar84) * bVar41 | (bVar41 >= bVar84) * bVar84) == bVar84) &
                  bVar49 | bVar8;
      pbVar2[5] = -((byte)((bVar42 < bVar85) * bVar42 | (bVar42 >= bVar85) * bVar85) == bVar85) &
                  bVar50 | bVar9;
      pbVar2[6] = -((byte)((bVar43 < bVar86) * bVar43 | (bVar43 >= bVar86) * bVar86) == bVar86) &
                  bVar51 | bVar10;
      pbVar2[7] = -((byte)((bVar44 < bVar87) * bVar44 | (bVar44 >= bVar87) * bVar87) == bVar87) &
                  bVar52 | bVar11;
      pbVar2[8] = -((byte)((bVar72 < bVar88) * bVar72 | (bVar72 >= bVar88) * bVar88) == bVar88) &
                  bVar53 | bVar12;
      pbVar2[9] = -((byte)((bVar73 < bVar89) * bVar73 | (bVar73 >= bVar89) * bVar89) == bVar89) &
                  bVar54 | bVar13;
      pbVar2[10] = -((byte)((bVar74 < bVar90) * bVar74 | (bVar74 >= bVar90) * bVar90) == bVar90) &
                   bVar55 | bVar14;
      pbVar2[0xb] = -((byte)((bVar75 < bVar91) * bVar75 | (bVar75 >= bVar91) * bVar91) == bVar91) &
                    bVar56 | bVar15;
      pbVar2[0xc] = -((byte)((bVar76 < bVar92) * bVar76 | (bVar76 >= bVar92) * bVar92) == bVar92) &
                    bVar57 | bVar16;
      pbVar2[0xd] = -((byte)((bVar77 < bVar93) * bVar77 | (bVar77 >= bVar93) * bVar93) == bVar93) &
                    bVar58 | bVar17;
      pbVar2[0xe] = -((byte)((bVar78 < bVar94) * bVar78 | (bVar78 >= bVar94) * bVar94) == bVar94) &
                    bVar59 | bVar18;
      pbVar2[0xf] = -((byte)((bVar79 < bVar95) * bVar79 | (bVar79 >= bVar95) * bVar95) == bVar95) &
                    bVar60 | bVar19;
      pbVar1 = (byte *)((longlong)puVar63 + uVar71 + 0x10);
      *pbVar1 = -((byte)((bVar37 < bVar96) * bVar37 | (bVar37 >= bVar96) * bVar96) == bVar96) &
                bVar45 | bVar20;
      pbVar1[1] = -((byte)((bVar38 < bVar97) * bVar38 | (bVar38 >= bVar97) * bVar97) == bVar97) &
                  bVar46 | bVar21;
      pbVar1[2] = -((byte)((bVar39 < bVar98) * bVar39 | (bVar39 >= bVar98) * bVar98) == bVar98) &
                  bVar47 | bVar22;
      pbVar1[3] = -((byte)((bVar40 < bVar99) * bVar40 | (bVar40 >= bVar99) * bVar99) == bVar99) &
                  bVar48 | bVar23;
      pbVar1[4] = -((byte)((bVar41 < bVar100) * bVar41 | (bVar41 >= bVar100) * bVar100) == bVar100)
                  & bVar49 | bVar24;
      pbVar1[5] = -((byte)((bVar42 < bVar101) * bVar42 | (bVar42 >= bVar101) * bVar101) == bVar101)
                  & bVar50 | bVar25;
      pbVar1[6] = -((byte)((bVar43 < bVar102) * bVar43 | (bVar43 >= bVar102) * bVar102) == bVar102)
                  & bVar51 | bVar26;
      pbVar1[7] = -((byte)((bVar44 < bVar103) * bVar44 | (bVar44 >= bVar103) * bVar103) == bVar103)
                  & bVar52 | bVar27;
      pbVar1[8] = -((byte)((bVar72 < bVar104) * bVar72 | (bVar72 >= bVar104) * bVar104) == bVar104)
                  & bVar53 | bVar28;
      pbVar1[9] = -((byte)((bVar73 < bVar105) * bVar73 | (bVar73 >= bVar105) * bVar105) == bVar105)
                  & bVar54 | bVar29;
      pbVar1[10] = -((byte)((bVar74 < bVar106) * bVar74 | (bVar74 >= bVar106) * bVar106) == bVar106)
                   & bVar55 | bVar30;
      pbVar1[0xb] = -((byte)((bVar75 < bVar107) * bVar75 | (bVar75 >= bVar107) * bVar107) == bVar107
                     ) & bVar56 | bVar31;
      pbVar1[0xc] = -((byte)((bVar76 < bVar108) * bVar76 | (bVar76 >= bVar108) * bVar108) == bVar108
                     ) & bVar57 | bVar32;
      pbVar1[0xd] = -((byte)((bVar77 < bVar109) * bVar77 | (bVar77 >= bVar109) * bVar109) == bVar109
                     ) & bVar58 | bVar33;
      pbVar1[0xe] = -((byte)((bVar78 < bVar110) * bVar78 | (bVar78 >= bVar110) * bVar110) == bVar110
                     ) & bVar59 | bVar34;
      pbVar1[0xf] = -((byte)((bVar79 < bVar111) * bVar79 | (bVar79 >= bVar111) * bVar111) == bVar111
                     ) & bVar60 | bVar35;
      uVar71 = uVar71 + 0x20;
    } while (uVar67 != uVar71);
    if (param_2 != uVar67) {
      uVar71 = uVar67;
      if ((param_2 & 0x18) != 0) goto LAB_140ab7ef9;
      goto LAB_140ab7f53;
    }
  }
  uVar69 = (undefined7)((ulonglong)lVar62 >> 8);
  switch(param_2) {
  case 2:
    puVar65 = puVar63;
    if ((ushort)*puVar63 != 0x7864) goto LAB_140ab80fd;
LAB_140ab8093:
    puVar65 = (ulonglong *)&DAT_142130fb8;
LAB_140ab809a:
    uVar64 = (uint)*puVar65;
    uVar64 = uVar64 >> 0x18 | (uVar64 & 0xff0000) >> 8 | (uVar64 & 0xff00) << 8 | uVar64 << 0x18;
    if (uVar64 < 0x64783132 != 0x64783132 < uVar64) goto switchD_140ab7f93_default;
    uVar71 = 0;
    break;
  case 3:
    if (*(char *)((longlong)puVar63 + 2) == 'u' && (ushort)*puVar63 == 0x7063) {
LAB_140ab8073:
      puVar65 = &DAT_142130fc9;
      goto LAB_140ab80d1;
    }
  default:
switchD_140ab7f93_default:
    uVar71 = CONCAT71(uVar69,0xff);
    break;
  case 4:
    if ((uint)*puVar63 != 0x73656c67) {
      puVar65 = puVar63;
      if ((uint)*puVar63 == 0x70726177) goto LAB_140ab8073;
      goto LAB_140ab809a;
    }
LAB_140ab80f6:
    puVar65 = (ulonglong *)&DAT_142130fc7;
LAB_140ab80fd:
    if ((ushort)((ushort)*puVar65 << 8 | (ushort)*puVar65 >> 8) != 0x676c)
    goto switchD_140ab7f93_default;
    uVar71 = CONCAT71(uVar69,3);
    break;
  case 5:
    if (*(char *)((longlong)puVar63 + 4) == '2' && (uint)*puVar63 == 0x31643364) goto LAB_140ab8093;
    uVar64 = (uint)*puVar63;
    uVar64 = uVar64 >> 0x18 | (uVar64 & 0xff0000) >> 8 | (uVar64 & 0xff00) << 8 | uVar64 << 0x18;
    if (uVar64 == 0x6d657461) {
      uVar64 = 0x6c - *(byte *)((longlong)puVar63 + 4);
    }
    else {
      uVar64 = (uVar64 < 0x6d657462) - 1 | 1;
    }
    if (uVar64 != 0) goto switchD_140ab7f93_default;
    uVar71 = CONCAT71(uVar69,2);
    break;
  case 6:
    if (*(ushort *)((longlong)puVar63 + 4) == 0x6c67 && (uint)*puVar63 == 0x6e65706f)
    goto LAB_140ab80f6;
    uVar64 = (uint)*puVar63;
    uVar64 = uVar64 >> 0x18 | (uVar64 & 0xff0000) >> 8 | (uVar64 & 0xff00) << 8 | uVar64 << 0x18;
    uVar66 = 0x76756c6b;
    if (uVar64 == 0x76756c6b) {
      uVar64 = (uint)(ushort)(*(ushort *)((longlong)puVar63 + 4) << 8 |
                             *(ushort *)((longlong)puVar63 + 4) >> 8);
      uVar66 = 0x616e;
      iVar70 = 0;
      if (uVar64 != 0x616e) goto LAB_140ab7fed;
    }
    else {
LAB_140ab7fed:
      iVar70 = (uint)(uVar64 <= uVar66) * 2 + -1;
    }
    if (iVar70 != 0) goto switchD_140ab7f93_default;
    uVar71 = CONCAT71(uVar69,1);
    break;
  case 7:
    if (*(int *)((longlong)puVar63 + 3) == 0x78746365 && (uint)*puVar63 == 0x65726964)
    goto LAB_140ab8093;
    goto switchD_140ab7f93_default;
  case 8:
    puVar65 = puVar63;
    if (*puVar63 == 0x6b6361626c6c6166) {
      puVar65 = &DAT_142130fc9;
    }
LAB_140ab80d1:
    uVar71 = *puVar65;
    uVar71 = uVar71 >> 0x38 | (uVar71 & 0xff000000000000) >> 0x28 |
             (uVar71 & 0xff0000000000) >> 0x18 | (uVar71 & 0xff00000000) >> 8 |
             (uVar71 & 0xff000000) << 8 | (uVar71 & 0xff0000) << 0x18 | (uVar71 & 0xff00) << 0x28 |
             uVar71 << 0x38;
    if (uVar71 < 0x736f667477617265 != 0x736f667477617265 < uVar71) goto switchD_140ab7f93_default;
    uVar71 = CONCAT71(uVar69,4);
  }
  thunk_FUN_141ddd6a0(puVar63,param_2,1);
LAB_140ab813a:
  return uVar71 & 0xffffffff;
}