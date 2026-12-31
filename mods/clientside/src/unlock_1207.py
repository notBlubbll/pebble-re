"""Client-side command-gate unlocks for Pebble build 2026121602.

Creates a separate patched executable. Never edits the source, never overwrites
an output file, and refuses any build other than the exact supported one.

What it changes (all same-length byte edits, each asserted against the original):

  dispatcher gates            /day, /night, /time, /weather, /visit and the
                              operator command block stop rejecting the local
                              session
  creative-inventory gates    the 14-condition local state gate in
                              0x1403B70E0 is bypassed (the rewritten 1602
                              creative give path), and the two hard-denied
                              item ids (MINECART 314, WIZARD_HAT 637) are
                              allowed; the 749-entry catalogue is range checked
                              natively, so the old 206-entry whitelist jump is
                              gone.

What it cannot do: grant server permissions. Every server-enforced command
(/tp, /op, /kick, ...) still sends the same request and the server still
decides. "That command is unavailable in this session." is the unknown-local-
command fallback and is deliberately left untouched: it is what an unrecognised
command prints, so redirecting it into a handler would run the wrong command.

See mods/clientside/README.md for the address-level evidence and the risks.
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000

NOP2 = b"\x90\x90"
NOP6 = b"\x90" * 6

# (name, VA, exact original bytes, replacement bytes)
SCALAR_PATCHES = [
    # --- command dispatcher 0x14006CF30 (build 2026121602) -----------------
    # Operator command block entry: "cmp al,1 / jne 0x14006D2A6".
    ("operator-block-creative", 0x14006D25D, b"\x75\x47", NOP2),
    # "cmp byte [rcx+0xb552],0 / je 0x14006D2A6": same, for the operator flag.
    ("operator-block-flag", 0x14006D266, b"\x74\x3e", NOP2),
    # /day and /night: "cmp byte [r12+0xb550],1 / je 0x14006D564" -> jmp.
    ("day-night-creative", 0x14006D532, b"\x74\x30", b"\xeb\x30"),
    # /time and /weather: "cmp byte [r12+0xb550],0 / je skip" -> fall through.
    ("time-weather-mode", 0x14006D562, b"\x74\x31", NOP2),
    # /time and /weather: "cmp byte [r12+0x8130],1 / jne skip" -> fall through.
    ("time-weather-permission", 0x14006D56D, b"\x75\x26", NOP2),
    # /visit: "cmp byte [r12+0x8568],0 / je 0x14006ECD5" (mirror requirement).
    ("visit-mirror", 0x14006D8EF, b"\x0f\x84\xe0\x13\x00\x00", NOP6),
    # Inside a connected test realm the dispatcher takes a restricted branch.
    # "je 0x14006D664" -> unconditional jmp: always run the local chain.
    ("local-dispatch-in-test-realm", 0x14006D58F, b"\x0f\x84\xcf\x00\x00\x00",
     b"\xe9\xd0\x00\x00\x00\x90"),
    # /time set: "test dil,dil / je <refusal>" -> fall through.
    ("time-set-permission", 0x1400E4984, b"\x74\x31", NOP2),
    # --- creative inventory give path 0x1403B70E0 (build 2026121602) --------
    # The rewritten function has the same 14-branch local-state gate cluster;
    # all branches target the silent deny block 0x1403B71DC. NOP them all so
    # the item path runs without the live-world/test-realm/state conditions.
    ("creative-inventory-gate-1", 0x1403B7135, b"\x0f\x85\xa1\x00\x00\x00", NOP6),
    ("creative-inventory-gate-2", 0x1403B7142, b"\x0f\x84\x94\x00\x00\x00", NOP6),
    ("creative-inventory-gate-3", 0x1403B714F, b"\x0f\x85\x87\x00\x00\x00", NOP6),
    ("creative-inventory-gate-4", 0x1403B715C, b"\x75\x7e", NOP2),
    ("creative-inventory-gate-5", 0x1403B7168, b"\x75\x72", NOP2),
    ("creative-inventory-gate-6", 0x1403B7174, b"\x75\x66", NOP2),
    ("creative-inventory-gate-7", 0x1403B7180, b"\x75\x5a", NOP2),
    ("creative-inventory-gate-8", 0x1403B7189, b"\x75\x51", NOP2),
    ("creative-inventory-gate-9", 0x1403B7192, b"\x75\x48", NOP2),
    ("creative-inventory-gate-10", 0x1403B719E, b"\x75\x3c", NOP2),
    ("creative-inventory-gate-11", 0x1403B71AA, b"\x74\x30", NOP2),
    ("creative-inventory-gate-12", 0x1403B71B3, b"\x75\x27", NOP2),
    ("creative-inventory-gate-13", 0x1403B71BC, b"\x74\x1e", NOP2),
    ("creative-inventory-gate-14", 0x1403B71C5, b"\x74\x15", NOP2),
    # Two hard-denied catalogue ids: 314 MINECART and 637 WIZARD_HAT.
    ("creative-inventory-hard-deny-1", 0x1403B722D, b"\x74\xad", NOP2),
    ("creative-inventory-hard-deny-2", 0x1403B7236, b"\x74\xa4", NOP2),
]

# 1602 creative-inventory anchors (the old 1207 sub_1402f3010 / 206-entry
# jump table is gone; the rewritten 0x60-byte catalogue holds ids 1..749).
CREATIVE_INVENTORY_FUNCTION = 0x1403B70E0
CREATIVE_INVENTORY_CATALOGUE = 0x142576F98
CREATIVE_INVENTORY_ITEM_COUNT = 749
CREATIVE_INVENTORY_GATES = [
    0x1403B7135, 0x1403B7142, 0x1403B714F, 0x1403B715C, 0x1403B7168,
    0x1403B7174, 0x1403B7180, 0x1403B7189, 0x1403B7192, 0x1403B719E,
    0x1403B71AA, 0x1403B71B3, 0x1403B71BC, 0x1403B71C5,
]


# The private test realm handler gates on the owner byte client+0x8030.
# Skipping the branch lets /test run its local scenario.
TEST_REALM_PATCHES = [
    ("test-realm-owner-gate", 0x14016B790, b"\x75\x14", NOP2),
]


# Magic Mirror capability gates used by /tpa, /visit, /home and the friends
# panel (field.mirror_capability = client+0x8568, field.home_mirror_state =
# client+0x8570).  The /visit dispatcher gate is in SCALAR_PATCHES already.
TPA_PATCHES = [
    ("tpa-mirror-gate", 0x1400E655E, b"\x74\x0a", NOP2),
    ("tpa-send-helper-mirror-gate", 0x1400E6A72, b"\x75\x18", b"\xeb\x18"),
    ("visit-helper-mirror-gate", 0x1400E6C1D,
     b"\x80\xb9\x68\x85\x00\x00\x01\x75\x22", b"\x90" * 9),
    ("home-mirror-gate", 0x14006E1F7, b"\x74\x19", b"\xeb\x19"),
    ("friends-panel-mirror-flag", 0x14036DDAE,
     b"\x0f\xb6\xae\x68\x85\x00\x00", b"\xbd\x01\x00\x00\x00\x90\x90"),
    ("friends-panel-mirror-gate", 0x1403717CB,
     b"\x80\xb9\x68\x85\x00\x00\x00", b"\x80\xb9\x68\x85\x00\x00\xff"),
]


# --------------------------------------------------------------------------- #
# build 2001 (2026122001) - overlay tables, resolved by builds.mod_table
# --------------------------------------------------------------------------- #
# The client struct was relaid out between builds and not uniformly, so every
# gate below was re-identified by its role in the 2001 code and its tested
# field re-derived from the instructions around it:
#
#   creative_mode      0xB550 -> 0xB354   operator_flag      0xB552 -> 0xB357
#   creative latch     0xB553 -> 0xB358   time_permission    0x8130 -> 0x6912
#   test_owner         0x8030 -> 0x67F0   mirror_capability  0x8568 -> 0x6DB8
#   home mirror state  0x8570 -> 0x6DC0   fly_capability     0x14DF5 -> 0x1A3E9
#
# Roles: the dispatcher gates live in the command dispatcher around
# 0x1403F69xx-0x1403F71xx, the /tpa and /visit helper mirror gates in
# 0x1401044xx-0x140104Bxx, the friends panel in 0x140405C9A/0x1404090EB and the
# creative inventory at 0x140462620 (deny block 0x140462775, catalogue
# 0x142DF8B58, 755 items).
_2001_SHA256 = "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816"
_2103_SHA256 = "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada"
_2301_SHA256 = "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9"
_2801_SHA256 = "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2"

BUILDS = {
    "2001": {
        "creative-unlocker": {
            "SOURCE_SHA256": _2001_SHA256,
            # Same 24 documented gates as 1602 minus time-set-permission: the
            # 2001 time handler (0x140102B30) has no `test dil,dil` gate any
            # more - the 1602 branch was a constant-taken dead branch and the
            # 2001 code runs the block unconditionally (0x140102DD5).
            "SCALAR_PATCHES": [
                # --- 2001 command dispatcher --------------------------------
                # operator block: movzx eax,[rbx+0xB354]; cmp al,1; jne
                ("operator-block-creative", 0x1403F690F, b"\x75\x48", NOP2),
                # cmp byte [rbx+0xB357],0; je
                ("operator-block-flag", 0x1403F6918, b"\x74\x3F", NOP2),
                # /day /night: cmp [rbx+0xB354],1; je time-permission check
                ("day-night-creative", 0x1403F6ECB, b"\x74\x2E", b"\xeb\x2E"),
                # /time /weather: cmp [rbx+0xB354],0; je skip
                ("time-weather-mode", 0x1403F6EF9, b"\x74\x2D", NOP2),
                # /time /weather: cmp [rbx+0x6912],1; jne skip
                ("time-weather-permission", 0x1403F6F02, b"\x75\x24", NOP2),
                # /visit: cmp [rbx+0x6DB8],0; je dispatcher done
                ("visit-mirror", 0x1403F710D, b"\x0f\x84\x2c\x1f\x00\x00", NOP6),
                # connected test realm: je 0x1403F7000 -> jmp 0x1403F7000
                ("local-dispatch-in-test-realm", 0x1403F6F22,
                 b"\x0f\x84\xd8\x00\x00\x00", b"\xe9\xd9\x00\x00\x00\x90"),
                # --- 2001 creative inventory 0x140462620 --------------------
                # Gate branches to the silent deny block 0x140462775, in
                # order: [0xB354]!=1, [0x1A3E9]==0, [0x1A3EA]!=0, [0xC068]!=0,
                # [0x6FE8]!=-1, [0x6FA8]!=-1, [0x6FC8]!=-1, [0x67F1]!=0,
                # [0x67F3]!=0, [0x6B08]==-1, test-realm helper false,
                # [0x6DC0]==-1 (x2 paths), [0x6FA0]!=1, [0x4BB8]==0,
                # [0xB358]==0.
                ("creative-inventory-gate-1", 0x14046269E,
                 b"\x0f\x85\xd1\x00\x00\x00", NOP6),
                ("creative-inventory-gate-2", 0x1404626AB,
                 b"\x0f\x84\xc4\x00\x00\x00", NOP6),
                ("creative-inventory-gate-3", 0x1404626B8,
                 b"\x0f\x85\xb7\x00\x00\x00", NOP6),
                ("creative-inventory-gate-4", 0x1404626C5,
                 b"\x0f\x85\xaa\x00\x00\x00", NOP6),
                ("creative-inventory-gate-5", 0x1404626D5,
                 b"\x0f\x85\x9a\x00\x00\x00", NOP6),
                ("creative-inventory-gate-6", 0x1404626E5,
                 b"\x0f\x85\x8a\x00\x00\x00", NOP6),
                ("creative-inventory-gate-7", 0x1404626F5, b"\x75\x7e", NOP2),
                ("creative-inventory-gate-8", 0x1404626FE, b"\x75\x75", NOP2),
                ("creative-inventory-gate-9", 0x140462707, b"\x75\x6c", NOP2),
                ("creative-inventory-gate-10", 0x14046271C, b"\x74\x57", NOP2),
                ("creative-inventory-gate-11", 0x14046272B, b"\x74\x48", NOP2),
                # path A of the home/realm discriminant: jne continue -> jmp
                ("creative-inventory-gate-12", 0x14046273A,
                 b"\x75\x0b", b"\xeb\x0b"),
                # path B of the same discriminant
                ("creative-inventory-gate-13", 0x140462745, b"\x74\x2e", NOP2),
                ("creative-inventory-gate-14", 0x14046274E, b"\x75\x25", NOP2),
                ("creative-inventory-gate-15", 0x140462757, b"\x74\x1c", NOP2),
                ("creative-inventory-gate-16", 0x140462760, b"\x74\x13", NOP2),
                # MINECART 0x13A
                ("creative-inventory-hard-deny-1", 0x1404627CC,
                 b"\x74\xa7", NOP2),
                # WIZARD_HAT 0x27D: clear bit 0 of the hard-deny bitmap
                # movabs rdx,0x8201580001 -> 0x8201580000
                ("creative-inventory-hard-deny-2", 0x1404627B5,
                 b"\x48\xba\x01\x00\x58\x01\x82\x00\x00\x00",
                 b"\x48\xba\x00\x00\x58\x01\x82\x00\x00\x00"),
            ],
            "CREATIVE_INVENTORY_FUNCTION": 0x140462620,
            "CREATIVE_INVENTORY_CATALOGUE": 0x142DF8B58,
            "CREATIVE_INVENTORY_ITEM_COUNT": 755,
            "CREATIVE_INVENTORY_GATES": [
                0x14046269E, 0x1404626AB, 0x1404626B8, 0x1404626C5,
                0x1404626D5, 0x1404626E5, 0x1404626F5, 0x1404626FE,
                0x140462707, 0x14046271C, 0x14046272B, 0x14046273A,
                0x140462745, 0x14046274E, 0x140462757, 0x140462760,
            ],
        },
        "test-realm": {
            "SOURCE_SHA256": _2001_SHA256,
            # /test handler 0x14019FFA0: cmp byte [rcx+0x67F0],1; jne
            # (same function shape as 1602 0x14016B780 / [rcx+0x8030])
            "TEST_REALM_PATCHES": [
                ("test-realm-owner-gate", 0x14019FFB0, b"\x75\x14", NOP2),
            ],
        },
        "tpa-unlocker": {
            "SOURCE_SHA256": _2001_SHA256,
            "TPA_PATCHES": [
                # /tpa handler 0x140104460: cmp [rcx+0x6DB8],0; je
                ("tpa-mirror-gate", 0x14010447E, b"\x74\x0a", NOP2),
                # /tpa send helper: cmp [rcx+0x6DB8],0; jne item check
                ("tpa-send-helper-mirror-gate", 0x140104992,
                 b"\x75\x18", b"\xeb\x18"),
                # /visit helper 0x140104B30: cmp [rcx+0x6DB8],1; jne
                ("visit-helper-mirror-gate", 0x140104B3D,
                 b"\x80\xb9\xb8\x6d\x00\x00\x01\x75\x22", b"\x90" * 9),
                # /home: cmp dword [rbx+0x6DC0],1; je
                ("home-mirror-gate", 0x1403F7FEB, b"\x74\x18", b"\xeb\x18"),
                # friends panel: movzx r15d,byte [rax+0x6DB8] -> mov r15d,1
                ("friends-panel-mirror-flag", 0x140405C9A,
                 b"\x44\x0f\xb6\xb8\xb8\x6d\x00\x00",
                 b"\x41\xbf\x01\x00\x00\x00\x90\x90"),
                # friends panel: cmp byte [rax+0x6DB8],0 -> compare 0xFF
                ("friends-panel-mirror-gate", 0x1404090EB,
                 b"\x80\xb8\xb8\x6d\x00\x00\x00", b"\x80\xb8\xb8\x6d\x00\x00\xff"),
            ],
        },
    },
    # ----------------------------------------------------------------------- #
    # 2103 (2026122103) - same key set as 2001; every site re-identified in the
    # 2103 code.  Client struct fields moved again:
    #
    #   creative_mode     0xB354 -> 0xB294   operator_flag    0xB357 -> 0xB297
    #   creative latch    0xB358 -> 0xB295   time_permission  0x6912 -> 0x6852
    #   test_owner        0x67F0 -> 0x6730   mirror_capability 0x6DB8 -> 0x6CF8
    #   home mirror state 0x6DC0 -> 0x6D00   fly_capability    0x1A3E9 -> 0x1A389
    #
    # The /time set handler keeps the 2001 shape: no `test dil,dil` gate, so
    # there is no time-set-permission entry here either.
    # ----------------------------------------------------------------------- #
    "2103": {
        "creative-unlocker": {
            "SOURCE_SHA256": _2103_SHA256,
            "SCALAR_PATCHES": [
                # --- 2103 command dispatcher --------------------------------
                # operator block: movzx eax,[rbx+0xB294]; cmp al,1; jne
                ("operator-block-creative", 0x14040066F, b"\x75\x48", NOP2),
                # cmp byte [rbx+0xB297],0; je
                ("operator-block-flag", 0x140400678, b"\x74\x3F", NOP2),
                # /day /night: cmp [rbx+0xB294],1; je time-permission check
                ("day-night-creative", 0x140400C2B, b"\x74\x2E", b"\xeb\x2E"),
                # /time /weather: cmp [rbx+0xB294],0; je skip
                ("time-weather-mode", 0x140400C59, b"\x74\x2D", NOP2),
                # /time /weather: cmp [rbx+0x6852],1; jne skip
                ("time-weather-permission", 0x140400C62, b"\x75\x24", NOP2),
                # /visit: cmp [rbx+0x6CF8],0; je dispatcher done
                ("visit-mirror", 0x140400E6D, b"\x0f\x84\x2c\x1f\x00\x00", NOP6),
                # connected test realm: je 0x140400D60 -> jmp 0x140400D60
                ("local-dispatch-in-test-realm", 0x140400C82,
                 b"\x0f\x84\xd8\x00\x00\x00", b"\xe9\xd9\x00\x00\x00\x90"),
                # --- 2103 creative inventory 0x14046D8C0 --------------------
                # Gate branches to the silent deny block 0x14046DA15, in
                # order: [0xB294]!=1, [0x1A389]==0, [0x1A38A]!=0, [0xBFA8]!=0,
                # [0x6F28]!=-1, [0x6EE8]!=-1, [0x6F08]!=-1, [0x6731]!=0,
                # [0x6733]!=0, [0xB295]==1, test-realm helper false,
                # [0x6D00]==-1 (x2 paths), [0x6EE0]!=1, [0x4AF8]==0,
                # [0xB298]==0.
                ("creative-inventory-gate-1", 0x14046D93E,
                 b"\x0f\x85\xd1\x00\x00\x00", NOP6),
                ("creative-inventory-gate-2", 0x14046D94B,
                 b"\x0f\x84\xc4\x00\x00\x00", NOP6),
                ("creative-inventory-gate-3", 0x14046D958,
                 b"\x0f\x85\xb7\x00\x00\x00", NOP6),
                ("creative-inventory-gate-4", 0x14046D965,
                 b"\x0f\x85\xaa\x00\x00\x00", NOP6),
                ("creative-inventory-gate-5", 0x14046D975,
                 b"\x0f\x85\x9a\x00\x00\x00", NOP6),
                ("creative-inventory-gate-6", 0x14046D985,
                 b"\x0f\x85\x8a\x00\x00\x00", NOP6),
                ("creative-inventory-gate-7", 0x14046D995, b"\x75\x7E", NOP2),
                ("creative-inventory-gate-8", 0x14046D99E, b"\x75\x75", NOP2),
                ("creative-inventory-gate-9", 0x14046D9A7, b"\x75\x6C", NOP2),
                ("creative-inventory-gate-10", 0x14046D9BC, b"\x74\x57", NOP2),
                ("creative-inventory-gate-11", 0x14046D9CB, b"\x74\x48", NOP2),
                # path A of the home/realm discriminant: jne continue -> jmp
                ("creative-inventory-gate-12", 0x14046D9DA,
                 b"\x75\x0B", b"\xeb\x0B"),
                # path B of the same discriminant
                ("creative-inventory-gate-13", 0x14046D9E5, b"\x74\x2E", NOP2),
                ("creative-inventory-gate-14", 0x14046D9EE, b"\x75\x25", NOP2),
                ("creative-inventory-gate-15", 0x14046D9F7, b"\x74\x1C", NOP2),
                ("creative-inventory-gate-16", 0x14046DA00, b"\x74\x13", NOP2),
                # MINECART 0x13A
                ("creative-inventory-hard-deny-1", 0x14046DA6C,
                 b"\x74\xA7", NOP2),
                # WIZARD_HAT 0x27D: clear bit 0 of the hard-deny bitmap
                # movabs rdx,0x8201580001 -> 0x8201580000
                ("creative-inventory-hard-deny-2", 0x14046DA55,
                 b"\x48\xba\x01\x00\x58\x01\x82\x00\x00\x00",
                 b"\x48\xba\x00\x00\x58\x01\x82\x00\x00\x00"),
            ],
            "CREATIVE_INVENTORY_FUNCTION": 0x14046D8C0,
            "CREATIVE_INVENTORY_CATALOGUE": 0x142EB1E90,
            "CREATIVE_INVENTORY_ITEM_COUNT": 755,
            "CREATIVE_INVENTORY_GATES": [
                0x14046D93E, 0x14046D94B, 0x14046D958, 0x14046D965,
                0x14046D975, 0x14046D985, 0x14046D995, 0x14046D99E,
                0x14046D9A7, 0x14046D9BC, 0x14046D9CB, 0x14046D9DA,
                0x14046D9E5, 0x14046D9EE, 0x14046D9F7, 0x14046DA00,
            ],
        },
        "test-realm": {
            "SOURCE_SHA256": _2103_SHA256,
            # /test handler 0x1401A3420: cmp byte [rcx+0x6730],1; jne
            "TEST_REALM_PATCHES": [
                ("test-realm-owner-gate", 0x1401A3430, b"\x75\x14", NOP2),
            ],
        },
        "tpa-unlocker": {
            "SOURCE_SHA256": _2103_SHA256,
            "TPA_PATCHES": [
                # /tpa handler 0x140104F20: cmp [rcx+0x6CF8],0; je
                ("tpa-mirror-gate", 0x140104F3E, b"\x74\x0A", NOP2),
                # /tpa send helper: cmp [rcx+0x6CF8],0; jne item check
                ("tpa-send-helper-mirror-gate", 0x140105452,
                 b"\x75\x18", b"\xeb\x18"),
                # /visit helper 0x1401055F0: cmp [rcx+0x6CF8],1; jne
                ("visit-helper-mirror-gate", 0x1401055FD,
                 b"\x80\xb9\xf8\x6c\x00\x00\x01\x75\x22", b"\x90" * 9),
                # /home: cmp dword [rbx+0x6D00],1; je
                ("home-mirror-gate", 0x140401D4B, b"\x74\x18", b"\xeb\x18"),
                # friends panel: movzx r15d,byte [rax+0x6CF8] -> mov r15d,1
                ("friends-panel-mirror-flag", 0x14040F92C,
                 b"\x44\x0f\xb6\xb8\xf8\x6c\x00\x00",
                 b"\x41\xbf\x01\x00\x00\x00\x90\x90"),
                # friends panel: cmp byte [rax+0x6CF8],0 -> compare 0xFF
                ("friends-panel-mirror-gate", 0x140412ECB,
                 b"\x80\xb8\xf8\x6c\x00\x00\x00", b"\x80\xb8\xf8\x6c\x00\x00\xff"),
            ],
        },
    },
    # ----------------------------------------------------------------------- #
    # 2301 (2026122301) - same key set as 2103; every site re-identified in the
    # 2301 code.  The client struct grew again and moved in several blocks:
    #
    #   creative_mode     0xB294 -> 0xFB9C   operator_flag    0xB297 -> 0xFB9F
    #   creative latch    0xB295 -> 0xFB9D   time_permission  0x6852 -> 0xB062
    #   test_owner        0x6730 -> 0xAF40   mirror_capability 0x6CF8 -> 0xB508
    #   home mirror state 0x6D00 -> 0xB510
    #
    # The command dispatcher gates are byte-identical to 2103's (only the
    # tested field operands moved), so each was confirmed by disassembling the
    # branch and reading its `cmp` operand.
    # ----------------------------------------------------------------------- #
    "2301": {
        "creative-unlocker": {
            "SOURCE_SHA256": _2301_SHA256,
            "SCALAR_PATCHES": [
                # --- 2301 command dispatcher --------------------------------
                # operator block: movzx eax,[rbx+0xFB9C]; cmp al,1; jne
                ("operator-block-creative", 0x1403FF93F, b"\x75\x48", NOP2),
                # cmp byte [rbx+0xFB9F],0; je
                ("operator-block-flag", 0x1403FF948, b"\x74\x3F", NOP2),
                # /day /night: cmp [rbx+0xFB9C],1; je time-permission check
                ("day-night-creative", 0x1403FFEFB, b"\x74\x2E", b"\xEB\x2E"),
                # /time /weather: cmp [rbx+0xFB9C],0; je skip
                ("time-weather-mode", 0x1403FFF29, b"\x74\x2D", NOP2),
                # /time /weather: cmp [rbx+0xB062],1; jne skip
                ("time-weather-permission", 0x1403FFF32, b"\x75\x24", NOP2),
                # /visit: cmp [rbx+0xB508],0; je dispatcher done
                ("visit-mirror", 0x14040013D, b"\x0F\x84\x2C\x1F\x00\x00", NOP6),
                # connected test realm: je 0x140400030 -> jmp 0x140400030
                ("local-dispatch-in-test-realm", 0x1403FFF52,
                 b"\x0F\x84\xD8\x00\x00\x00", b"\xE9\xD9\x00\x00\x00\x90"),
                # --- 2301 creative inventory 0x14046C6F0 --------------------
                # Gate branches to the silent deny block 0x14046C845, in
                # order: [0xFB9C]!=1, [0x1A541]==0, [0x1A542]!=0, [0x108E0]!=0,
                # [0xB768]!=-1, [0xB728]!=-1, [0xB748]!=-1, [0xAF41]!=0,
                # [0xAF43]!=0, [0xFB9D]==1, test-realm helper false,
                # [0xB510]==-1 (x2 paths), [0xB720]!=1, [0x92D8]==0,
                # [0xFBA0]==0.
                ("creative-inventory-gate-1", 0x14046C76E,
                 b"\x0F\x85\xD1\x00\x00\x00", NOP6),
                ("creative-inventory-gate-2", 0x14046C77B,
                 b"\x0F\x84\xC4\x00\x00\x00", NOP6),
                ("creative-inventory-gate-3", 0x14046C788,
                 b"\x0F\x85\xB7\x00\x00\x00", NOP6),
                ("creative-inventory-gate-4", 0x14046C795,
                 b"\x0F\x85\xAA\x00\x00\x00", NOP6),
                ("creative-inventory-gate-5", 0x14046C7A5,
                 b"\x0F\x85\x9A\x00\x00\x00", NOP6),
                ("creative-inventory-gate-6", 0x14046C7B5,
                 b"\x0F\x85\x8A\x00\x00\x00", NOP6),
                ("creative-inventory-gate-7", 0x14046C7C5, b"\x75\x7E", NOP2),
                ("creative-inventory-gate-8", 0x14046C7CE, b"\x75\x75", NOP2),
                ("creative-inventory-gate-9", 0x14046C7D7, b"\x75\x6C", NOP2),
                ("creative-inventory-gate-10", 0x14046C7EC, b"\x74\x57", NOP2),
                ("creative-inventory-gate-11", 0x14046C7FB, b"\x74\x48", NOP2),
                # path A of the home/realm discriminant: jne continue -> jmp
                ("creative-inventory-gate-12", 0x14046C80A,
                 b"\x75\x0B", b"\xEB\x0B"),
                # path B of the same discriminant
                ("creative-inventory-gate-13", 0x14046C815, b"\x74\x2E", NOP2),
                ("creative-inventory-gate-14", 0x14046C81E, b"\x75\x25", NOP2),
                ("creative-inventory-gate-15", 0x14046C827, b"\x74\x1C", NOP2),
                ("creative-inventory-gate-16", 0x14046C830, b"\x74\x13", NOP2),
                # MINECART 0x13A
                ("creative-inventory-hard-deny-1", 0x14046C89C,
                 b"\x74\xA7", NOP2),
                # WIZARD_HAT 0x27D: clear bit 0 of the hard-deny bitmap
                # movabs rdx,0x8201580001 -> 0x8201580000
                ("creative-inventory-hard-deny-2", 0x14046C885,
                 b"\x48\xBA\x01\x00\x58\x01\x82\x00\x00\x00",
                 b"\x48\xBA\x00\x00\x58\x01\x82\x00\x00\x00"),
            ],
            "CREATIVE_INVENTORY_FUNCTION": 0x14046C6F0,
            # The table base the function loads (`lea r8,[rip+...]` at
            # 0x14046C859 resolves to 0x142E27280; the 2103 constant is the
            # same lea target there).  755 contiguous 0x60-byte entries.
            "CREATIVE_INVENTORY_CATALOGUE": 0x142E27280,
            "CREATIVE_INVENTORY_ITEM_COUNT": 755,
            "CREATIVE_INVENTORY_GATES": [
                0x14046C76E, 0x14046C77B, 0x14046C788, 0x14046C795,
                0x14046C7A5, 0x14046C7B5, 0x14046C7C5, 0x14046C7CE,
                0x14046C7D7, 0x14046C7EC, 0x14046C7FB, 0x14046C80A,
                0x14046C815, 0x14046C81E, 0x14046C827, 0x14046C830,
            ],
        },
        "test-realm": {
            "SOURCE_SHA256": _2301_SHA256,
            # /test handler 0x1401A2960: cmp byte [rcx+0xAF40],1; jne
            # 0x1403E645C in the server-message dispatch sets the owner byte
            # (client+0xAF40 = 1 at 0x1403E9297) when a pong carries the PBTEST
            # tag.  At sign-in the client pings with PBTEST\x00\x03; the server
            # answers either that same nonce (echo) or nonce+1 (PBTEST\x00\x04).
            # Replace the 64-bit compare against PBTEST\x04 with a version-byte
            # mask so BOTH reach the writer while rax stays intact for the
            # PBTIER\x04 compare at 0x1403E646F (which reloads rcx anyway):
            #   mov rcx, 0x5042544553540004; cmp rax, rcx   (48 b9 .. 48 39 c8)
            #   -> mov rcx, rax; shr rcx, 8; cmp ecx, 0x45535400
            "TEST_REALM_PATCHES": [
                ("test-realm-owner-gate", 0x1401A2970, b"\x75\x14", NOP2),
                ("test-realm-owner-pong", 0x1403E645C,
                 b"\x48\xb9\x04\x00\x54\x53\x45\x54\x42\x50\x48\x39\xc8",
                 b"\x48\x89\xc1\x48\xc1\xe9\x08\x81\xf9\x00\x54\x53\x45"),
            ],
        },
        "tpa-unlocker": {
            "SOURCE_SHA256": _2301_SHA256,
            "TPA_PATCHES": [
                # /tpa handler: cmp [rcx+0xB508],0; je
                ("tpa-mirror-gate", 0x1401053CE, b"\x74\x0A", NOP2),
                # /tpa send helper: cmp [rcx+0xB508],0; jne item check
                ("tpa-send-helper-mirror-gate", 0x1401058E2,
                 b"\x75\x18", b"\xEB\x18"),
                # /visit helper: cmp [rcx+0xB508],1; jne
                ("visit-helper-mirror-gate", 0x140105A8D,
                 b"\x80\xB9\x08\xB5\x00\x00\x01\x75\x22", b"\x90" * 9),
                # /home: cmp dword [rbx+0xB510],1; je
                ("home-mirror-gate", 0x14040101B, b"\x74\x18", b"\xEB\x18"),
                # friends panel: movzx r15d,byte [rax+0xB508] -> mov r15d,1
                ("friends-panel-mirror-flag", 0x14040EC9C,
                 b"\x44\x0F\xB6\xB8\x08\xB5\x00\x00",
                 b"\x41\xBF\x01\x00\x00\x00\x90\x90"),
                # friends panel: cmp byte [rax+0xB508],0 -> compare 0xFF
                ("friends-panel-mirror-gate", 0x14041223B,
                 b"\x80\xB8\x08\xB5\x00\x00\x00", b"\x80\xB8\x08\xB5\x00\x00\xFF"),
            ],
        },
    },
    # ----------------------------------------------------------------------- #
    # 2801 (2026122801) - same key set as 2301; every site re-identified in
    # the 2801 code.  The client struct grew again and moved in several blocks:
    #
    #   creative_mode      0xFB9C -> 0xD814  operator_flag     0xFB9F -> 0xD817
    #   creative latch     0xFB9D -> 0xD815  time_permission   0xB062 -> 0x3DEA
    #   test_owner         0xAF40 -> 0xB4D0  mirror_capability 0xB508 -> 0x40C8
    #   home mirror state 0xB510 -> 0x40D0
    #
    # The 2801 command dispatcher is 0x1404B0020; its /day /night /time
    # /weather /visit gates carry the same instruction shapes with the new
    # displacements (_re/decompiled/zword/2801/unlock_dispatcher.c).  The
    # drift candidate for day-night-creative, time-weather-*, and
    # local-dispatch-in-test-realm landed elsewhere, so they were located by
    # the command-string compares and the tested fields.
    # ----------------------------------------------------------------------- #
    "2801": {
        "creative-unlocker": {
            "SOURCE_SHA256": _2801_SHA256,
            "SCALAR_PATCHES": [
                # --- 2801 command dispatcher 0x1404B0020 --------------------
                # operator block: movzx eax,[rbx+0xD814]; cmp al,1; jne
                ("operator-block-creative", 0x1404B05E8, b"\x75\x48", NOP2),
                # cmp byte [rbx+0xD817],0; je
                ("operator-block-flag", 0x1404B05F1, b"\x74\x3F", NOP2),
                # /day /night: cmp [rbx+0xD814],1; je time-permission check
                ("day-night-creative", 0x1404B0BAA, b"\x74\x2E", b"\xEB\x2E"),
                # /time /weather: cmp [rbx+0xD814],0; je skip
                ("time-weather-mode", 0x1404B0BD8, b"\x74\x2D", NOP2),
                # /time /weather: cmp [rbx+0x3DEA],1; jne skip
                ("time-weather-permission", 0x1404B0BE1, b"\x75\x24", NOP2),
                # /visit: cmp [rbx+0x40C8],0; je dispatcher done
                ("visit-mirror", 0x1404B0E02, b"\x0F\x84\xCB\x21\x00\x00", NOP6),
                # connected test realm: je 0x1404B0CDF -> jmp 0x1404B0CDF
                ("local-dispatch-in-test-realm", 0x1404B0C01,
                 b"\x0F\x84\xD8\x00\x00\x00", b"\xE9\xD9\x00\x00\x00\x90"),
                # --- 2801 creative inventory 0x140523D50 -------------------
                # Gate branches to the silent deny block 0x140523EA5, in
                # order: [0xD814]!=1, [0x1C299]==0, [0x1C29A]!=0, [0x77A8]!=0,
                # [0xB758]!=-1, [0x4300]!=-1, [0x4320]!=-1, [0xB4D1]!=0,
                # [0xB4D3]!=0, [0xD815]==1, test-realm helper false,
                # [0x40D0]==-1 (x2 paths), [0x42F8]!=1, [0x3C58]==0,
                # [0xD818]==0.
                ("creative-inventory-gate-1", 0x140523DCE,
                 b"\x0F\x85\xD1\x00\x00\x00", NOP6),
                ("creative-inventory-gate-2", 0x140523DDB,
                 b"\x0F\x84\xC4\x00\x00\x00", NOP6),
                ("creative-inventory-gate-3", 0x140523DE8,
                 b"\x0F\x85\xB7\x00\x00\x00", NOP6),
                ("creative-inventory-gate-4", 0x140523DF5,
                 b"\x0F\x85\xAA\x00\x00\x00", NOP6),
                ("creative-inventory-gate-5", 0x140523E05,
                 b"\x0F\x85\x9A\x00\x00\x00", NOP6),
                ("creative-inventory-gate-6", 0x140523E15,
                 b"\x0F\x85\x8A\x00\x00\x00", NOP6),
                ("creative-inventory-gate-7", 0x140523E25, b"\x75\x7E", NOP2),
                ("creative-inventory-gate-8", 0x140523E2E, b"\x75\x75", NOP2),
                ("creative-inventory-gate-9", 0x140523E37, b"\x75\x6C", NOP2),
                ("creative-inventory-gate-10", 0x140523E4C, b"\x74\x57", NOP2),
                ("creative-inventory-gate-11", 0x140523E5B, b"\x74\x48", NOP2),
                # path A of the home/realm discriminant: jne continue -> jmp
                ("creative-inventory-gate-12", 0x140523E6A,
                 b"\x75\x0B", b"\xEB\x0B"),
                # path B of the same discriminant
                ("creative-inventory-gate-13", 0x140523E75, b"\x74\x2E", NOP2),
                ("creative-inventory-gate-14", 0x140523E7E, b"\x75\x25", NOP2),
                ("creative-inventory-gate-15", 0x140523E87, b"\x74\x1C", NOP2),
                ("creative-inventory-gate-16", 0x140523E90, b"\x74\x13", NOP2),
                # MINECART 0x13A
                ("creative-inventory-hard-deny-1", 0x140523EFC,
                 b"\x74\xA7", NOP2),
                # WIZARD_HAT 0x27D: clear bit 0 of the hard-deny bitmap
                # movabs rdx,0x8201580001 -> 0x8201580000
                ("creative-inventory-hard-deny-2", 0x140523EE5,
                 b"\x48\xBA\x01\x00\x58\x01\x82\x00\x00\x00",
                 b"\x48\xBA\x00\x00\x58\x01\x82\x00\x00\x00"),
            ],
            "CREATIVE_INVENTORY_FUNCTION": 0x140523D50,
            # The table base the function loads (`lea r8,[rip+...]` at
            # 0x140523EB9 resolves to 0x1437199B0).  815 contiguous
            # 0x60-byte entries: the entry id field at +0x50 runs 1..815
            # (build 2301 had 755).
            "CREATIVE_INVENTORY_CATALOGUE": 0x1437199B0,
            "CREATIVE_INVENTORY_ITEM_COUNT": 815,
            "CREATIVE_INVENTORY_GATES": [
                0x140523DCE, 0x140523DDB, 0x140523DE8, 0x140523DF5,
                0x140523E05, 0x140523E15, 0x140523E25, 0x140523E2E,
                0x140523E37, 0x140523E4C, 0x140523E5B, 0x140523E6A,
                0x140523E75, 0x140523E7E, 0x140523E87, 0x140523E90,
            ],
        },
        "test-realm": {
            "SOURCE_SHA256": _2801_SHA256,
            # /test handler 0x1401F13A0: cmp byte [rcx+0xB4D0],1; jne.
            # In the 2801 server-message dispatch 0x140473BF0 the PBTEST\x04
            # compare at 0x14048F6CC is the same instruction as 2301's, and
            # its je target 0x140492F48 reaches `mov byte [rax+0xB4D0],1` at
            # 0x140492F4D.  The same version-byte mask keeps rax intact for
            # the PBTIER\x04 compare at 0x14048F6DF.
            "TEST_REALM_PATCHES": [
                ("test-realm-owner-gate", 0x1401F13B0, b"\x75\x14", NOP2),
                ("test-realm-owner-pong", 0x14048F6CC,
                 b"\x48\xB9\x04\x00\x54\x53\x45\x54\x42\x50\x48\x39\xC8",
                 b"\x48\x89\xC1\x48\xC1\xE9\x08\x81\xF9\x00\x54\x53\x45"),
            ],
        },
        "tpa-unlocker": {
            "SOURCE_SHA256": _2801_SHA256,
            "TPA_PATCHES": [
                # /tpa handler 0x140133EE0: cmp [rcx+0x40C8],0; je
                ("tpa-mirror-gate", 0x140133EFE, b"\x74\x0A", NOP2),
                # /tpa send helper 0x1401343E0: cmp [rcx+0x40C8],0; jne item check
                ("tpa-send-helper-mirror-gate", 0x140134412,
                 b"\x75\x18", b"\xEB\x18"),
                # /visit helper 0x1401345B0: cmp [rcx+0x40C8],1; jne
                ("visit-helper-mirror-gate", 0x1401345BD,
                 b"\x80\xB9\xC8\x40\x00\x00\x01\x75\x22", b"\x90" * 9),
                # /home: cmp dword [rbx+0x40D0],1; je
                ("home-mirror-gate", 0x1404B1FA5, b"\x74\x18", b"\xEB\x18"),
                # friends panel: movzx edi,byte [rax+0x40C8] -> mov edi,1
                ("friends-panel-mirror-flag", 0x1404C0F19,
                 b"\x0F\xB6\xB8\xC8\x40\x00\x00",
                 b"\xBF\x01\x00\x00\x00\x90\x90"),
                # friends panel: cmp byte [rax+0x40C8],0 -> compare 0xFF
                ("friends-panel-mirror-gate", 0x1404C385B,
                 b"\x80\xB8\xC8\x40\x00\x00\x00",
                 b"\x80\xB8\xC8\x40\x00\x00\xFF"),
            ],
        },
    },
}


def patch_image(source, expect_sha256=SOURCE_SHA256, with_test_realm=False):
    """Return (patched_bytes, [applied patch names]).

    `expect_sha256` exists only so a previously staged build (for example one
    that already carries the /v trigger) can be extended. Every original byte
    at every patch site is still asserted below.
    """
    if hashlib.sha256(source).hexdigest() != expect_sha256:
        raise ValueError("source does not match the expected build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")

    result = bytearray(source)
    applied = []

    def write_va(va, data, original):
        offset = pe.get_offset_from_rva(va - IMAGE_BASE)
        current = bytes(result[offset:offset + len(original)])
        if current != original:
            raise ValueError(f"unexpected bytes at {va:#x}: {current.hex()} != {original.hex()}")
        result[offset:offset + len(data)] = data

    for name, va, original, replacement in SCALAR_PATCHES:
        write_va(va, replacement, original)
        applied.append(name)

    if with_test_realm:
        for name, va, original, replacement in TEST_REALM_PATCHES:
            write_va(va, replacement, original)
            applied.append(name)

    return bytes(result), applied


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="unmodified 2026121602 Pebble.exe")
    parser.add_argument("output", type=Path, nargs="?",
                        help="new output file; must not already exist")
    parser.add_argument("--list", action="store_true", help="list the patches and exit")
    parser.add_argument("--dry-run", action="store_true",
                        help="verify the source and every original byte, write nothing")
    parser.add_argument("--source-sha256", default=SOURCE_SHA256,
                        help="expected source hash when extending an already staged build")
    parser.add_argument("--with-test-realm", action="store_true",
                        help="also skip the /test owner gate (unverified realm switch)")
    args = parser.parse_args()

    if args.list:
        for name, va, original, replacement in SCALAR_PATCHES:
            print(f"{name:38} {va:#x}  {original.hex()} -> {replacement.hex()}")
        for name, va, original, replacement in TEST_REALM_PATCHES:
            print(f"{name:38} {va:#x}  {original.hex()} -> {replacement.hex()}  (--with-test-realm)")
        return

    if not args.dry_run and args.output is None:
        parser.error("an output path is required unless --list or --dry-run is used")
    if args.output is not None and args.source.resolve() == args.output.resolve():
        parser.error("source and output must be different files")

    try:
        modified, applied = patch_image(args.source.read_bytes(), args.source_sha256,
                                        args.with_test_realm)
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        parser.exit(1, f"Not patched: {exc}\n")

    if args.dry_run:
        print(f"Verified {len(applied)} patches against {args.source}; nothing written.")
        return

    try:
        with args.output.open("xb") as out:
            out.write(modified)
    except OSError as exc:
        parser.exit(1, f"Not patched: {exc}\n")
    print(f"Created {args.output} with {len(applied)} patches; the original was not modified.")
    print("Local effects only. Server permissions and server-side validation are unchanged.")


if __name__ == "__main__":
    main()
