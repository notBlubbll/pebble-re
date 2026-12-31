_2801_SHA256 = "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2"

_H2801 = {
    # --- chat-submit chain (2301 0x140078E70 + 0x114A0, uniform) ---------- #
    "HOOK": 0x14008A38D,                   # call 0x141B0C0A0 (trim)
    "ORIGINAL": bytes.fromhex("e80e1da801"),
    "RESUME": 0x14008A392,
    "TRIM": 0x141B0C0A0,
    "EPILOGUE": 0x14008A808,
    "CHAT_PATH": 0x14008A466,              # lea rax,[rsp+0x1a0] (god chat hook)
    "PRINTER": 0x1403C5F60,
    "MODE_APPLY": 0x140434600,
    "DISPATCHER": 0x1404B0020,
    "CHAIN": 0x14008A310,                  # chat-submit entry (call target)
    "REPLACE_HOOK": 0x14008A3AB,           # mov rsi,rax ; mov rdi,rdx
    "REPLACE_ORIGINAL": bytes.fromhex("4889c64889d7"),
    "REPLACE_RESUME": 0x14008A3B1,
    "TICK_HOOK": 0x1403E629D,              # mov rcx,[r15+0x19b48]
    "TICK_ORIGINAL": bytes.fromhex("498b8f489b0100"),
    "TICK_RESUME": 0x1403E62A4,
    "CLEARCHAT_STR": 0x142EA29D9,          # first /clearchat copy
    # --- T-chat input routing --------------------------------------------- #
    "ROUTE_HOOK": 0x14005A964,             # cmp byte [r12],'/'
    "ROUTE_ORIGINAL": bytes.fromhex("41803c242f0f8572020000"),
    "ROUTE_COMMAND": 0x14005A96F,          # mov rcx,rdi ; ... (+0xB: cmp uses a SIB)
    "ROUTE_CHAT": 0x14005ABE1,             # plain-chat path
    "DECLINE_CALL_HOOK": 0x14005A978,      # call 0x14008A310
    "DECLINE_CALL_ORIGINAL": bytes.fromhex("e893f90200"),
    "DECLINE_MARK_HOOK": 0x14008A46E,      # mov [rsp+0x420], rax
    "DECLINE_MARK_ORIGINAL": bytes.fromhex("4889842420040000"),
    "DECLINE_MARK_RESUME": 0x14008A476,
    "DECLINE_CLEANUP": 0x14005F673,
    "DECLINE_SEND": 0x14005ABE1,
    # --- plain send site (kept for the key set; not installed) ------------- #
    "SEND_HOOK": 0x14005F3C9,              # cmp byte [rdi+0xe398],0
    "SEND_ORIGINAL": bytes.fromhex("80bf98e3000000"),
    "SEND_RESUME": 0x14005F3D0,
    "SEND_CLEANUP": 0x14005F673,
    # --- dispatcher entry -------------------------------------------------- #
    "DISPATCH_HOOK": 0x1404B0020,          # push r15 ; push r14 ; push r13
    "DISPATCH_ORIGINAL": bytes.fromhex("415741564155"),
    "DISPATCH_REPLAY": 0x1404B0026,        # +6: push r12
    # --- caves (caves.py CAVES["2801"]; the 2301 slot offsets) -------------- #
    # .xdata spare (0x143D05DE4, 0x21C; 0x1C file-backed + 0x200 mapped tail)
    "STUB_ADDRESS": 0x143D05DE4,           # main stub                +0x00
    "SHARED_ROUTER_ADDRESS": 0x143D05E64,  # handler return router    +0x80
    "ROUTE_STUB_ADDRESS": 0x143D05E7E,     # T-chat routing stub      +0x9A
    # .reloc mapped tail (0x143D3B800, 0x800; tp +0, god +0x110)
    "CLEAR_STUB_ADDRESS": 0x143D3BAB0,     # +0x2B0
    "REPLACE_STUB_ADDRESS": 0x143D3BB38,   # +0x338
    "TRAMPOLINE_ADDRESS": 0x143D3BBAA,     # +0x3AA
    # .reloc padding (0x143D3B61C, 0x1E4)
    "DECLINE_MARK_STUB_ADDRESS": 0x143D3B61C,   # +0x00
    "DECLINE_CALL_STUB_ADDRESS": 0x143D3B654,   # +0x38
    "DECLINE_CLIENT_ADDRESS": 0x143D3B68C,      # +0x70
    "DECLINE_FLAG_ADDRESS": 0x143D3B694,        # +0x78
    "DECLINE_LEN_ADDRESS": 0x143D3B69C,         # +0x80
    # .idata spare (0x143D0C2FC, 0xD04; potlings spawn at +0xE8)
    "SPAWN_STUB_ADDRESS": 0x143D0C2FC,
    # .rsrc spare (0x143D1C580, 0x80)
    "WE_STUB_ADDRESS": 0x143D1C580,
    # .pdata spare (0x143ACD960, 0x6A0; 0xA0 file-backed + 0x600 mapped tail)
    "LOCAL_SCAN_ADDRESS": 0x143ACD9D0,     # +0x70
    "SEND_REPLAY_ADDRESS": 0x143ACDF60,    # +0x600 (not installed)
    "SEND_STUB_ADDRESS": 0x143ACDF70,      # +0x610 (not installed)
    "MISS_ROUTER_ADDRESS": 0x143ACDA44,    # +0xE4
    # .rdata spare (0x14372DE5C, 0x130)
    "LOCAL_TABLE_ADDRESS": 0x14372DE5C,    # +0x00, 7 rows
    "HELPER_DATA_ADDRESS": 0x14372DECC,    # +0x70, helper data block
    # .tls spare (0x143D0D010, 0x1F0)
    "SLOT_CLIENT": 0x143D0D1BA,            # +0x1AA
    "SLOT_SITE": 0x143D0D1C2,              # +0x1B2
    "SLOT_CONT": 0x143D0D1C8,              # +0x1B8
    "DISPATCH_STUB_ADDRESS": 0x143D0D1D0,  # +0x1C0
    # --- table shape ------------------------------------------------------- #
    "LOCAL_ROW_SIZE": 16,
    "LOCAL_TABLE_ROWS": 7,
    # --- helper code caves, in placement order ----------------------------- #
    # The 2801 helper code (0x3D8) is larger than any single free run next to
    # the other chain stubs, so it is assembled as one logical stream and
    # placed across these zero runs.  Every internal reference is rel32 and
    # recomputed against the physical addresses.
    #
    # Only runs whose *file* bytes are zero (or that lie past the file end)
    # can be used: pbmod.apply_mods checks every patch against the source file,
    # and a VA in a mapped zero tail is addressed by its would-be file offset,
    # which for .text/.pdata/.idata-beyond-0x312 lands in another section's raw
    # data.  Every run is a 2801 cave family (caves.py CAVES["2801"]); the
    # first .xdata run starts at +0xAD because the 2801 chat-route stub is
    # 0x13 bytes (`cmp byte [r12],'/'` needs a SIB byte), one byte longer than
    # the 2301 stub's 0x12.
    "HELPER_CAVES": (
        (0x143D0C4FC, 0x112),              # .idata +0x200 (mapped tail, 0x112
                                          #   zero file bytes before data)
        (0x143D05E91, 0x9C),               # .xdata +0xAD (after our slots)
        (0x143D3B6A4, 0x8A),               # .reloc padding +0x88 (after the
                                          #   decline stubs)
        (0x143D0C361, 0x83),               # .idata +0x65 (before potlings)
        (0x142E687C0, 0x70),               # .data padding +0x50
        (0x14372DF3C, 0x50),               # .rdata padding +0xE0
        (0x143ACDA50, 0x26),               # .pdata padding +0xF0
        (0x143D1C5DF, 0x21),               # .rsrc +0x5F
        (0x142DCD830, 0x13),               # .text padding +0x360 (13 zero file
                                          #   bytes, then client data)
        (0x143D3B8EC, 0x24),               # .reloc tail gap between tp-command
                                          #   and god-mode stubs
    ),
    # --- client fields ----------------------------------------------------- #
    # Every field below is proved at its own 2801 instruction (see
    # docs/builds/2801/pins-slash.md), never by assuming one delta for the
    # whole block.
    "POSITION": 0x1BC50,
    "PREVIOUS": 0x1BC5C,
    "VELOCITY": 0x1BC68,
    "YAW": 0x1BC74,
    "PITCH": 0x1BC78,
    "SPAWN": 0x1BD6C,
    "SPAWN_Z": 0x1BD74,
    "RESPAWN": 0x1BB1C,
    "RESPAWN_Z": 0x1BB24,
    "REALM": 0x40D0,
    # Current realm key String (Vec layout cap +0, ptr +8, len +0x10): the
    # native tick recognises the Hub DIMENSION by key `zhub`.
    "REALM_KEY_PTR": 0x40E0,
    "REALM_KEY_LEN": 0x40E8,
    "COINS": 0x19B50,
    "FLY_CAP": 0x1C299,
    "FLY_TOGGLE": 0x1BD13,
}
