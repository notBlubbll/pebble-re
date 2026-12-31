_2801_SHA256 = "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9"

_H2801 = {
    # --- chat-submit chain (2103 0x1400788F0 + 0x580, uniform) -------------- #
    "HOOK": 0x140078EED,                   # call 0x140B96480 (trim)
    "ORIGINAL": bytes.fromhex("e88ed5b100"),
    "RESUME": 0x140078EF2,
    "TRIM": 0x140B96480,
    "EPILOGUE": 0x140079368,
    "CHAT_PATH": 0x140078FC6,               # lea rax,[rsp+0x190] (god chat hook)
    "PRINTER": 0x14032B0A0,
    "MODE_APPLY": 0x14038DE80,
    "DISPATCHER": 0x1403FF380,
    "CHAIN": 0x140078E70,                   # chat-submit entry (call target)
    "REPLACE_HOOK": 0x140078F0B,            # mov rsi,rax ; mov rdi,rdx
    "REPLACE_ORIGINAL": bytes.fromhex("4889c64889d7"),
    "REPLACE_RESUME": 0x140078F11,
    "TICK_HOOK": 0x14034281F,               # mov rcx,[r15+0x1950]
    "TICK_ORIGINAL": bytes.fromhex("498b8f50190000"),
    "TICK_RESUME": 0x140342826,
    "CLEARCHAT_STR": 0x1426F2339,           # first /clearchat copy
    # --- T-chat input routing --------------------------------------------- #
    "ROUTE_HOOK": 0x14004D230,              # cmp byte [r14],'/'
    "ROUTE_ORIGINAL": bytes.fromhex("41803e2f0f85d7040000"),
    "ROUTE_COMMAND": 0x14004D23A,           # mov rcx,rdi ; ...
    "ROUTE_CHAT": 0x14004D711,              # plain-chat path
    "DECLINE_CALL_HOOK": 0x14004D243,       # call 0x140078E70
    "DECLINE_CALL_ORIGINAL": bytes.fromhex("e828bc0200"),
    "DECLINE_MARK_HOOK": 0x140078FCE,       # mov [rsp+0x3c0], rax
    "DECLINE_MARK_ORIGINAL": bytes.fromhex("48898424c0030000"),
    "DECLINE_MARK_RESUME": 0x140078FD6,
    "DECLINE_CLEANUP": 0x14004F7FF,
    "DECLINE_SEND": 0x14004D711,
    # --- plain send site (kept for the key set; not installed) ------------- #
    "SEND_HOOK": 0x14004F423,               # cmp byte [rdi+0x112a2],0
    "SEND_ORIGINAL": bytes.fromhex("80bfa212010000"),
    "SEND_RESUME": 0x14004F42A,
    "SEND_CLEANUP": 0x14004F7FF,
    # --- dispatcher entry -------------------------------------------------- #
    "DISPATCH_HOOK": 0x1403FF380,           # push r15 ; push r14 ; push r13
    "DISPATCH_ORIGINAL": bytes.fromhex("415741564155"),
    "DISPATCH_REPLAY": 0x1403FF386,         # +6: push r12
    # --- caves ------------------------------------------------------------- #
    # .xdata spare (0x143419EB8, 0x148 file-backed)
    "STUB_ADDRESS": 0x143419EB8,           # main stub                +0x00
    "SHARED_ROUTER_ADDRESS": 0x143419F38,  # handler return router    +0x80
    "ROUTE_STUB_ADDRESS": 0x143419F52,     # T-chat routing stub      +0x9A
    # .reloc mapped tail (0x14344AC00, 0x400; tp +0, god +0x110)
    "CLEAR_STUB_ADDRESS": 0x14344AEB0,     # +0x2B0
    "REPLACE_STUB_ADDRESS": 0x14344AF38,   # +0x338
    "TRAMPOLINE_ADDRESS": 0x14344AFAA,     # +0x3AA
    # .reloc padding (0x14344AAEE, 0x20)
    "DECLINE_MARK_STUB_ADDRESS": 0x14344AAEE,   # +0x00
    "DECLINE_CALL_STUB_ADDRESS": 0x14344AB26,   # +0x38
    "DECLINE_CLIENT_ADDRESS": 0x14344AB5E,      # +0x70
    "DECLINE_FLAG_ADDRESS": 0x14344AB66,        # +0x78
    "DECLINE_LEN_ADDRESS": 0x14344AB6E,         # +0x80
    # .idata spare (0x1434202FC, 0xCE8; potlings spawn at +0xE8)
    "SPAWN_STUB_ADDRESS": 0x1434202FC,
    # .rsrc spare (0x143430580, 0x80)
    "WE_STUB_ADDRESS": 0x143430580,
    # .pdata spare (0x14322C390, 0xF0)
    "LOCAL_SCAN_ADDRESS": 0x14322C400,     # +0x70
    "SEND_REPLAY_ADDRESS": 0x14322C990,    # +0x600 (not installed)
    "SEND_STUB_ADDRESS": 0x14322C9A0,      # +0x610 (not installed)
    "MISS_ROUTER_ADDRESS": 0x14322C474,    # +0xE4
    # .rdata spare (0x142E392B4, 0x130)
    "LOCAL_TABLE_ADDRESS": 0x142E392B4,    # +0x00, 7 rows
    "HELPER_DATA_ADDRESS": 0x142E39324,    # +0x70, helper data block
    # .tls spare (0x143421010, 0x1F0)
    "SLOT_CLIENT": 0x1434211BA,            # +0x1AA
    "SLOT_SITE": 0x1434211C2,              # +0x1B2
    "SLOT_CONT": 0x1434211C8,              # +0x1B8
    "DISPATCH_STUB_ADDRESS": 0x1434211D0,  # +0x1C0
    # --- table shape ------------------------------------------------------- #
    "LOCAL_ROW_SIZE": 16,
    "LOCAL_TABLE_ROWS": 7,
    # --- helper code caves, in placement order ----------------------------- #
    # The 2801 helper code (0x3AD) is larger than any single free run next to
    # the other chain stubs, so it is assembled as one logical stream and
    # placed across these zero runs.  Every internal reference is rel32 and
    # recomputed against the physical addresses.
    #
    # Only runs whose *file* bytes are zero (or that lie past the file end)
    # can be used: pbmod.apply_mods checks every patch against the source file,
    # and a VA in a mapped zero tail is addressed by its would-be file offset,
    # which for .text/.pdata/.idata-beyond-0x312 lands in another section's raw
    # data.  Measured capacities (see .opencode-findings/2801/slash-prefix.md):
    "HELPER_CAVES": (
        (0x1434204FC, 0x112),              # .idata +0x200 (mapped tail, 0x112
                                          #   zero file bytes before data)
        (0x143419F64, 0x9C),               # .xdata +0xAC (after our slots)
        (0x14344AB76, 0x8A),               # .reloc zero run (after the decline
                                          #   stubs, before .reloc raw end)
        (0x143420361, 0x83),               # .idata +0x65 (before potlings)
        (0x1426BF990, 0x70),               # .data padding +0x50
        (0x142E39394, 0x50),               # .rdata padding +0xE0
        (0x14322C480, 0x26),               # .reloc tail +0x3DA (past the
                                          #   trampoline, at the file end)
        (0x1434305DF, 0x21),               # .rsrc +0x5F
        (0x142626CB0, 0x13),               # .text padding +0x325 (13 zero file
                                          #   bytes, then client data)
        (0x14344ACEC, 0x24),               # .reloc tail gap between tp-command
                                          #   and god-mode stubs
    ),
    # --- client fields ----------------------------------------------------- #
    # The client struct grew: every field below is proved at its own 2801
    # instruction (see .opencode-findings/2801/slash-prefix.md), never by
    # assuming one delta for the whole block.
    "POSITION": 0x19EF4,
    "PREVIOUS": 0x19F00,
    "VELOCITY": 0x19F0C,
    "YAW": 0x19F18,
    "PITCH": 0x19F1C,
    "SPAWN": 0x19FFC,
    "SPAWN_Z": 0x1A004,
    "RESPAWN": 0x19E04,
    "RESPAWN_Z": 0x19E0C,
    "REALM": 0xB510,
    # Current realm key String (Vec layout cap +0, ptr +8, len +0x10): the
    # native tick recognises the Hub DIMENSION by key `zhub`.
    "REALM_KEY_PTR": 0xB520,
    "REALM_KEY_LEN": 0xB528,
    "COINS": 0x1958,
    "FLY_CAP": 0x1A541,
    "FLY_TOGGLE": 0x19FAF,
}

#: The helper's data layout is internal to the blob, so it is shared with 2001.
_H2801_DATA = _H2001_DATA
_H2801_CODE = _H2001_CODE
_H2801_MSG = _H2001_MSG


def _build_helper_2801(spawn=DEFAULT_HALL_SPAWN):
    """The 2801 helper, split over three caves (see ``_H2801`` cave slots).

    Returns ``(pieces, offsets)``: ``pieces`` is ``[(VA, bytes)]`` and
    ``offsets`` maps every internal label to its physical address.  The logical
    code is emitted as one stream, then placed in .reloc tail, .idata spare and
    .xdata spare; rel32 fields are recomputed across the segment boundaries.
    """
    values = tuple(float(v) for v in spawn)
    if len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise ValueError("invalid Hall spawn point")
    h = _H2801
    a = _Asm(0)                            # logical stream, physical later
    absolute = {name: h["HELPER_DATA_ADDRESS"] + offset
                for name, offset in _H2801_DATA.items()}
    absolute.update({
        "resume": h["RESUME"], "epilogue": h["EPILOGUE"], "printer": h["PRINTER"],
        "dispatcher": h["DISPATCHER"], "mode_apply": h["MODE_APPLY"],
        "clear": h["CLEAR_STUB_ADDRESS"], "spawn_stub": h["SPAWN_STUB_ADDRESS"],
        "tick_resume": h["TICK_RESUME"], "resume_abs": h["RESUME"],
    })

    # --- single-slash dispatch -------------------------------------------- #
    a.emit("4883ff02")                 # cmp rdi, 2
    a.jcc("84", "t_cs")                # je t_cs
    a.emit("4883ff04")                 # cmp rdi, 4
    a.jcc("84", "t_four")              # je t_four
    a.emit("4883ff05")                 # cmp rdi, 5
    a.jcc("84", "t_hall")              # je t_hall
    a.emit("4883ff06")                 # cmp rdi, 6
    a.jcc("84", "t_spawn")             # je t_spawn
    a.emit("4883ff07")                 # cmp rdi, 7
    a.jcc("82", "clear")               # jb clear
    # /gold <digits> and /summon share length 7; gold first (1602 order)
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or eax, 0x20202020
    a.emit("3d2f676f6c")               # cmp eax, '/gol'
    a.jcc("85", "t_summon")            # jne t_summon
    a.emit("0fb64604")                 # movzx eax, byte [rsi+4]
    a.emit("83c820")                   # or eax, 0x20
    a.emit("3c64")                     # cmp al, 'd'
    a.jcc("85", "t_summon")            # jne t_summon
    a.emit("8a4605")                   # mov al, [rsi+5]
    a.emit("3c20")                     # cmp al, ' '
    a.jcc("84", "gold")                # je gold
    a.emit("3c09")                     # cmp al, 9
    a.jcc("84", "gold")                # je gold
    # --- /summon ----------------------------------------------------------- #
    a.label("t_summon")
    a.emit("4883ff07")                 # cmp rdi, 7
    a.jcc("82", "clear")               # jb clear
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or eax, 0x20202020
    a.emit("3d2f73756d")               # cmp eax, '/sum'
    a.jcc("85", "clear")               # jne clear
    a.emit("0fb74604")                 # movzx eax, word [rsi+4]
    a.emit("0d20200000")               # or eax, 0x2020
    a.emit("663d6d6f")                 # cmp ax, 'mo'
    a.jcc("85", "clear")               # jne clear
    a.emit("0fb64606")                 # movzx eax, byte [rsi+6]
    a.emit("83c820")                   # or eax, 0x20
    a.emit("3c6e")                     # cmp al, 'n'
    a.jcc("85", "clear")               # jne clear
    a.emit("4883ff07")                 # cmp rdi, 7
    a.jcc("84", "summon_go")           # je summon_go
    a.emit("8a4607")                   # mov al, [rsi+7]
    a.emit("3c20")                     # cmp al, ' '
    a.jcc("84", "summon_go")           # je summon_go
    a.emit("3c09")                     # cmp al, 9
    a.jcc("85", "clear")               # jne clear
    a.label("summon_go")
    a.emit("c6062e")                   # mov byte [rsi], '.'
    a.emit("c6460173")                 # mov byte [rsi+1], 's'
    a.emit("56")                       # push rsi
    a.emit("488d4ff9")                 # lea rcx, [rdi-7]
    a.emit("488d57fb")                 # lea rdx, [rdi-5]
    a.emit("4989f0")                   # mov r8, rsi
    a.emit("498d7007")                 # lea rsi, [r8+7]
    a.emit("498d7802")                 # lea rdi, [r8+2]
    a.emit("f3a4")                     # rep movsb
    a.emit("4889d7")                   # mov rdi, rdx
    a.emit("5e")                       # pop rsi
    a.jmp("resume")

    # --- /c and /s --------------------------------------------------------- #
    a.label("t_cs")
    a.emit("0fb706")                   # movzx eax, word [rsi]
    a.emit("0d20200000")               # or eax, 0x2020
    a.emit("663d2f63")                 # cmp ax, '/c'
    a.jcc("84", "c_dot")               # je c_dot: the server's .c (mode toggle)
    a.emit("663d2f73")                 # cmp ax, '/s'
    a.jcc("85", "clear")               # jne clear
    a.emit("31d2")                     # xor edx, edx
    a.label("apply_mode")
    a.emit("4889d9")                   # mov rcx, rbx
    a.emit("4531c0")                   # xor r8d, r8d
    a.call("mode_apply")
    a.jmp("epilogue")
    # `/c` (exactly) used to call the client's own mode-apply routine: a local
    # creative the server never learns about, so it did not last in a server
    # world (dev 2026-12-27: "/edit then /c didnt put me in creative edit mode
    # in hub"). It is now rewritten to the server's `.c`, which toggles the mode
    # and answers with game_mode; `/s` keeps the local apply.
    a.label("c_dot")
    a.emit("c6062e")                   # mov byte [rsi], '.'
    a.jmp("resume")

    # --- /fly and /hub (length 4) ------------------------------------------ #
    a.label("t_four")
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or eax, 0x20202020
    a.emit("3d2f666c79")               # cmp eax, '/fly'
    a.jcc("84", "fly")                 # je
    a.emit("3d2f687562")               # cmp eax, '/hub'
    a.jcc("85", "clear")               # jne clear
    a.jmp("hub_guard")

    # --- /hall and /edit (length 5) --------------------------------------- #
    a.label("t_hall")
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or
    a.emit("3d2f656469")               # cmp eax, '/edi'
    a.jcc("85", "t_hall_check")        # jne t_hall_check
    a.jmp("hub_arm_guard")             # keep the line; arm only outside the Hub
    a.label("t_hall_check")
    a.emit("3d2f68616c")               # cmp eax, '/hal'
    a.jcc("85", "clear")               # jne
    a.emit("0fb64604")                 # movzx eax, byte [rsi+4]
    a.emit("83c820")                   # or eax, 0x20
    a.emit("3c6c")                     # cmp al, 'l'
    a.jcc("85", "clear")               # jne
    a.jmp("hall_mark")

    # --- /spawn ------------------------------------------------------------ #
    a.label("t_spawn")
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or
    a.emit("3d2f737061")               # cmp eax, '/spa'
    a.jcc("85", "clear")               # jne
    a.emit("0fb74604")                 # movzx eax, word [rsi+4]
    a.emit("0d20200000")               # or
    a.emit("663d776e")                 # cmp ax, 'wn'
    a.jcc("85", "clear")               # jne
    a.emit("83bb" + struct.pack("<I", h["REALM"]).hex() + "01")   # cmp dword [rbx+REALM], 1
    a.jcc("85", "spawn_go")            # jne spawn_go
    a.lea("r11", "hall_spawn")
    a.emit("f2410f1013")               # movsd xmm2, [r11]
    a.emit("f3410f104b08")             # movss xmm1, [r11+8]
    a.emit("f20f1193" + struct.pack("<I", h["SPAWN"]).hex())       # movsd [rbx+SPAWN], xmm2
    a.emit("f30f118b" + struct.pack("<I", h["SPAWN_Z"]).hex())     # movss [rbx+SPAWN_Z], xmm1
    a.emit("f20f1193" + struct.pack("<I", h["RESPAWN"]).hex())     # movsd [rbx+RESPAWN], xmm2
    a.emit("f30f118b" + struct.pack("<I", h["RESPAWN_Z"]).hex())   # movss [rbx+RESPAWN_Z], xmm1
    a.label("spawn_go")
    a.jmp("spawn_stub")

    # --- /gold ------------------------------------------------------------- #
    a.label("gold")
    a.emit("31c0")                     # xor eax, eax
    a.emit("4c8d4e06")                 # lea r9, [rsi+6]
    a.emit("4889fa")                   # mov rdx, rdi
    a.emit("4883ea06")                 # sub rdx, 6
    a.emit("4885d2")                   # test rdx, rdx
    a.jcc("84", "gold_store")          # je
    a.label("gold_loop")
    a.emit("450fb611")                 # movzx r10d, byte [r9]
    a.emit("4183ea30")                 # sub r10d, 0x30
    a.emit("4183fa09")                 # cmp r10d, 9
    a.jcc8("77", "gold_store")         # ja
    a.emit("6bc00a")                   # imul eax, eax, 0xa
    a.emit("4401d0")                   # add eax, r10d
    a.emit("49ffc1")                   # inc r9
    a.emit("48ffca")                   # dec rdx
    a.jcc8("75", "gold_loop")          # jne
    a.label("gold_store")
    a.emit("8983" + struct.pack("<I", h["COINS"]).hex())           # mov [rbx+COINS], eax
    a.emit("4889d9")                   # mov rcx, rbx
    a.lea("rdx", "msg_gold")
    a.emit("41b8" + struct.pack("<I", len(_H2801_MSG["msg_gold"])).hex())
    a.call("printer")
    a.jmp("epilogue")

    # --- /fly -------------------------------------------------------------- #
    a.label("fly")
    a.emit("80bb" + struct.pack("<I", h["FLY_CAP"]).hex() + "00")  # cmp byte [rbx+FLY_CAP], 0
    a.jcc("84", "fly_nocap")           # je
    a.emit("80b3" + struct.pack("<I", h["FLY_TOGGLE"]).hex() + "01")  # xor byte [rbx+FLY_TOGGLE], 1
    a.emit("f683" + struct.pack("<I", h["FLY_TOGGLE"]).hex() + "01")  # test byte [rbx+FLY_TOGGLE], 1
    a.jcc("84", "fly_land")            # je
    a.lea("rdx", "msg_fly")
    a.emit("41b8" + struct.pack("<I", len(_H2801_MSG["msg_fly"])).hex())
    a.jmp("fly_print")
    a.label("fly_land")
    a.lea("rdx", "msg_land")
    a.emit("41b8" + struct.pack("<I", len(_H2801_MSG["msg_land"])).hex())
    a.jmp("fly_print")
    a.label("fly_nocap")
    a.lea("rdx", "msg_nocap")
    a.emit("41b8" + struct.pack("<I", len(_H2801_MSG["msg_nocap"])).hex())
    a.label("fly_print")
    a.emit("4889d9")                   # mov rcx, rbx
    a.call("printer")
    a.jmp("epilogue")

    # --- /hub and /edit arm guard ------------------------------------------- #
    # In OUR Hub (flag 1, realm Hall or hub dimension) the line is forwarded
    # WITHOUT arming the arrival snap: the server answers with the read-only
    # reload (/hub from /edit) or the "Already in the Hub." notice, and the
    # player keeps their position.  Everywhere else (/hall, the real Hall,
    # Home, another dimension) the bounded snap is armed as before.
    a.label("hub_guard")
    a.label("hub_arm_guard")
    a.lea("r11", "pending")
    a.emit("41807b0201")               # cmp byte [r11+2], 1 (OUR Hub)
    a.jcc("85", "arm")                 # jne arm
    a.emit("8b83" + struct.pack("<I", h["REALM"]).hex())  # mov eax, [rbx+REALM]
    a.emit("ffc8")                     # dec eax
    a.emit("83f801")                   # cmp eax, 1
    a.jcc("87", "arm")                 # ja arm   (1 = Hall, 2 = hub dimension)
    a.emit("c6062e")                   # mov byte [rsi], '.'
    a.jmp("resume")
    a.label("hall_mark")
    a.lea("r11", "pending")
    a.emit("41c6430202")               # mov byte [r11+2], 2
    a.label("arm")
    a.emit("6641c703" + struct.pack("<H", _ARM_TICKS).hex())     # mov word [r11], ARM_TICKS
    a.emit("c6062e")                   # mov byte [rsi], '.'
    a.jmp("resume")

    # --- shared exits ------------------------------------------------------- #
    a.label("resume")
    a.emit("4889f0")                   # mov rax, rsi
    a.emit("4889fa")                   # mov rdx, rdi
    a.jmp("resume_abs")

    # --- per-tick snap (entered with r15 = client) --------------------------- #
    a.label("tick")
    a.emit(h["TICK_ORIGINAL"].hex())    # replayed original
    a.emit("9c")                       # pushfq
    a.emit("50")                       # push rax
    a.emit("4153")                     # push r11
    a.lea("r11", "pending")
    a.emit("4183bf" + struct.pack("<I", h["REALM"]).hex() + "01")  # cmp dword [r15+REALM], 1
    a.jcc("85", "tick_clear")          # jne
    a.emit("41807b0200")               # cmp byte [r11+2], 0
    a.jcc("85", "tick_keep")           # jne
    a.emit("41c6430201")               # mov byte [r11+2], 1
    a.label("tick_keep")
    a.emit("6641833b00")               # cmp word [r11], 0
    a.jcc("84", "tick_done")           # je
    a.emit("6641ff0b")                 # dec word [r11]
    a.lea("r11", "hall_spawn")
    a.emit("498b87" + struct.pack("<I", h["POSITION"]).hex())     # mov rax, [r15+POSITION]
    a.emit("493b03")                   # cmp rax, [r11]
    a.jcc("85", "tick_snap")           # jne
    a.emit("418b87" + struct.pack("<I", h["POSITION"] + 8).hex()) # mov eax, [r15+POSITION+8]
    a.emit("413b4308")                 # cmp eax, [r11+8]
    a.jcc("84", "tick_done")           # je
    a.label("tick_snap")
    a.lea("r11", "pending")
    a.emit("6641c7030000")             # mov word [r11], 0
    a.lea("r11", "hall_spawn")
    a.emit("410f1003")                 # movups xmm0, [r11]
    a.emit("410f1187" + struct.pack("<I", h["POSITION"]).hex())   # movups [r15+POSITION], xmm0
    a.emit("410f1187" + struct.pack("<I", h["PREVIOUS"]).hex())   # movups [r15+PREVIOUS], xmm0
    a.emit("0f57c0")                   # xorps xmm0, xmm0
    a.emit("410f1187" + struct.pack("<I", h["VELOCITY"]).hex())   # movups [r15+VELOCITY], xmm0
    a.emit("f3410f1187" + struct.pack("<I", h["VELOCITY"] + 8).hex())  # movss [vel+8], xmm0
    a.emit("41c787" + struct.pack("<I", h["YAW"]).hex() + "db0fc93f")  # yaw = pi/2
    a.emit("41c787" + struct.pack("<I", h["PITCH"]).hex() + "00000000")  # pitch = 0
    a.jmp("tick_done")
    a.label("tick_clear")
    a.emit("41c6430200")               # mov byte [r11+2], 0
    a.label("tick_done")
    a.emit("415b")                     # pop r11
    a.emit("58")                       # pop rax
    a.emit("9d")                       # popfq
    a.jmp("tick_resume")

    # --- split placement ---------------------------------------------------- #
    segments = []
    placed = 0
    for address, capacity in h["HELPER_CAVES"]:
        if placed >= len(a.code):
            break
        limit = min(placed + capacity - 5, len(a.code))
        points = [p for p in a.split_points(limit) if p > placed]
        if not points:
            continue
        end = points[-1]
        segments.append((placed, end, address))
        placed = end
    if placed < len(a.code):
        raise ValueError(f"2801 helper code 0x{len(a.code):x} does not fit the "
                         f"available zero caves (placed 0x{placed:x})")
    pieces = a.place(segments, absolute)
    offsets = {name: a.physical(name) for name in a.labels}
    return pieces, offsets


_HELPER_2801_PIECES, _HELPER_2801_OFFSETS = _build_helper_2801()
#: The helper's mutable data block (Hall spawn, pending snap, Hub flag, messages)
#: lives in the .rdata padding after the local-command table.
_HELPER_2801_DATA_BLOCK = bytearray(_H2801_CODE)
struct.pack_into("<3f", _HELPER_2801_DATA_BLOCK, _H2801_DATA["hall_spawn"], *DEFAULT_HALL_SPAWN)
for _name, _payload in _H2801_MSG.items():
    _at = _H2801_DATA[_name]
    _HELPER_2801_DATA_BLOCK[_at:_at + len(_payload)] = _payload


def _h2801_at(name):
    return _HELPER_2801_OFFSETS[name]


def _make_helper_2801(spawn=DEFAULT_HALL_SPAWN):
    """The helper patches ``[(VA, bytes)]`` for the 2801 layout."""
    pieces, _offsets = _build_helper_2801(spawn)
    data = bytearray(_HELPER_2801_DATA_BLOCK)
    struct.pack_into("<3f", data, _H2801_DATA["hall_spawn"], *spawn)
    return pieces + [(_H2801["HELPER_DATA_ADDRESS"], bytes(data))]


_MAIN_STUB_2801 = {}


def _make_main_stub_2801(routing=ROUTING_LOCAL):
    """Thin chat-submit stub for 2801 (same shape as the 2001 one)."""
    if routing in _MAIN_STUB_2801:
        return _MAIN_STUB_2801[routing][0]
    h = _H2801
    a = _Asm(h["STUB_ADDRESS"])
    a.call(h["TRIM"])                  # the displaced call
    a.emit("4885d2")                   # test rdx, rdx
    a.jcc8("74", "resume")             # je resume
    a.emit("4889c6")                   # mov rsi, rax
    a.emit("4889d7")                   # mov rdi, rdx
    a.emit("48891d")
    a.fixups.append((len(a.code), 4, "client_slot"))
    a.code.extend(b"\x00" * 4)          # mov [rip+client_slot], rbx
    a.emit("c605")
    a.fixups.append((len(a.code), 4, "site_slot"))
    a.code.extend(b"\x00" * 4 + b"\x00")  # mov byte [rip+site_slot], 0
    a.lea("rax", "chain_miss")        # lea rax, [rip+chain_miss]
    a.emit("488905")
    a.fixups.append((len(a.code), 4, "cont_slot"))
    a.code.extend(b"\x00" * 4)          # mov [cont_slot], rax
    a.jmp("scan")                      # scan the local-command table first
    a.label("chain_miss")
    a.emit("4889f0")                   # mov rax, rsi  (resume contract)
    a.emit("4889fa")                   # mov rdx, rdi
    a.label("cont")
    a.emit("803e2f")                   # cmp byte [rsi], '/'
    a.jcc8("75", "trampoline")         # jne trampoline
    a.emit("4883ff02")                 # cmp rdi, 2
    a.jcc8("72", "single")             # jb single
    a.emit("807e012f")                 # cmp byte [rsi+1], '/'
    a.jcc8("75", "single")             # jne single
    if routing == ROUTING_LOCAL:
        a.emit("56")                   # push rsi
        a.emit("488d57ff")             # lea rdx, [rdi-1]
        a.emit("4889d1")               # mov rcx, rdx
        a.emit("4989f0")               # mov r8, rsi
        a.emit("498d7001")             # lea rsi, [r8+1]
        a.emit("4c89c7")               # mov rdi, r8
        a.emit("f3a4")                 # rep movsb
        a.emit("4889d7")               # mov rdi, rdx
        a.emit("5e")                   # pop rsi
        a.jmp("we_stub")               # jmp WE stub
    elif routing == ROUTING_SERVER:
        a.jmp("resume")                # leave // untouched
    else:
        raise ValueError(f"unknown WorldEdit routing: {routing!r}")
    a.label("single")
    a.jmp("helper")
    a.label("trampoline")
    a.jmp("trampoline_abs")
    a.label("resume")
    a.jmp("resume_abs")
    a.label("helper")
    a.jmp("helper_abs")
    a.label("we_stub")
    a.jmp("we_stub_abs")
    stub = a.finish({"resume_abs": h["RESUME"],
                     "helper_abs": h["HELPER_CAVES"][0][0],
                     "trampoline_abs": h["TRAMPOLINE_ADDRESS"],
                     "we_stub_abs": h["WE_STUB_ADDRESS"],
                     "scan": h["LOCAL_SCAN_ADDRESS"],
                     "client_slot": h["SLOT_CLIENT"],
                     "site_slot": h["SLOT_SITE"],
                     "cont_slot": h["SLOT_CONT"]})
    if len(stub) > 0x80:
        raise ValueError("2801 slash stub does not fit the .xdata spare")
    _MAIN_STUB_2801[routing] = (stub, h["STUB_ADDRESS"] + a.labels["cont"])
    return stub


def _make_local_scan_2801(cont_address):
    """Scan the local-command table for 2801 (same code as 2001)."""
    a = _Asm(_H2801["LOCAL_SCAN_ADDRESS"])
    a.emit("803e2e")                   # cmp byte [rsi], '.'
    a.jcc8("74", "first")              # je first
    a.emit("803e2f")                   # cmp byte [rsi], '/'
    a.jcc8("75", "nomatch")            # jne nomatch
    a.label("first")
    a.lea("r10", "table")              # lea r10, [rip+table]
    a.emit("41bb" + struct.pack("<I", _H2801["LOCAL_TABLE_ROWS"]).hex())  # mov r11d, rows
    a.label("row")
    a.emit("410fb60a")                 # movzx ecx, byte [r10]  prefix length
    a.emit("85c9")                     # test ecx, ecx
    a.jcc8("74", "nomatch")            # jz nomatch (unused row)
    a.emit("4839cf")                   # cmp rdi, rcx
    a.jcc8("76", "next")               # jbe next (text too short)
    a.emit("4531c0")                   # xor r8d, r8d
    a.label("cmp")
    a.emit("468a4c0601")               # mov r9b, [rsi+r8+1]   skip '.'/'/'
    a.emit("4180c920")                 # or r9b, 0x20
    a.emit("473a4c0202")               # cmp r9b, [r10+r8+2]
    a.jcc8("75", "next")               # jne next
    a.emit("41ffc0")                   # inc r8d
    a.emit("4139c8")                   # cmp r8d, ecx
    a.jcc8("72", "cmp")                # jb cmp
    a.emit("4c8d4101")                 # lea r8, [rcx+1]
    a.emit("4c39c7")                   # cmp rdi, r8
    a.jcc8("74", "hit")                # je hit (exact command)
    a.emit("468a0c06")                 # mov r9b, [rsi+r8]
    a.emit("4180f920")                 # cmp r9b, ' '
    a.jcc8("76", "hit")                # jbe hit (space, tab, control)
    a.label("next")
    a.emit("4983c210")                 # add r10, LOCAL_ROW_SIZE
    a.emit("41ffcb")                   # dec r11d
    a.jcc8("75", "row")                # jnz row
    a.label("nomatch")
    a.jmp("miss")
    a.label("hit")
    a.emit("458b420c")                 # mov r8d, [r10+0xc]  row-relative delta
    a.emit("4d63c0")                   # movsxd r8, r8d
    a.emit("4d01d0")                   # add r8, r10       runtime handler
    a.emit("488b1d")
    a.fixups.append((len(a.code), 4, "client_slot"))
    a.code.extend(b"\x00" * 4)          # mov rbx, [rip+client_slot]
    a.emit("41ffe0")                   # jmp r8
    return a.finish({"miss": _H2801["MISS_ROUTER_ADDRESS"],
                     "table": _H2801["LOCAL_TABLE_ADDRESS"],
                     "client_slot": _H2801["SLOT_CLIENT"]})


_MAIN_STUB_2801_LOCAL = _make_main_stub_2801(ROUTING_LOCAL)
_LOCAL_SCAN_2801 = _make_local_scan_2801(_MAIN_STUB_2801_LOCAL[1])


def _make_miss_router_2801():
    a = _Asm(_H2801["MISS_ROUTER_ADDRESS"])
    a.emit("ff25")
    a.fixups.append((len(a.code), 4, "cont_slot"))
    a.code.extend(b"\x00" * 4)          # jmp qword [rip+cont_slot]
    return a.finish({"cont_slot": _H2801["SLOT_CONT"]})


def _make_send_replay_2801():
    """Replay the plain-chat send instruction (field 0xC969 on 2801)."""
    a = _Asm(_H2801["SEND_REPLAY_ADDRESS"])
    a.emit("488b3d")
    a.fixups.append((len(a.code), 4, "client_slot"))
    a.code.extend(b"\x00" * 4)          # mov rdi, [rip+client_slot]
    a.emit(_H2801["SEND_ORIGINAL"].hex())  # cmp byte [rdi+0xc969], 0
    a.jmp("resume")
    return a.finish({"client_slot": _H2801["SLOT_CLIENT"],
                     "resume": _H2801["SEND_RESUME"]})


def _make_send_stub_2801():
    """Claim local commands at the plain chat send site (not installed)."""
    a = _Asm(_H2801["SEND_STUB_ADDRESS"])
    a.emit("48893d")
    a.fixups.append((len(a.code), 4, "client_slot"))
    a.code.extend(b"\x00" * 4)          # mov [client_slot], rdi
    a.emit("c605")
    a.fixups.append((len(a.code), 4, "site_slot"))
    a.code.extend(b"\x00" * 4 + b"\x01")  # mov byte [site_slot], 1
    a.lea("rax", "replay")
    a.emit("488905")
    a.fixups.append((len(a.code), 4, "cont_slot"))
    a.code.extend(b"\x00" * 4)          # mov [cont_slot], rax
    a.emit("488b7338")                 # mov rsi, [rbx+0x38]  text
    a.emit("488b7b40")                 # mov rdi, [rbx+0x40]  length
    a.jmp("scan")
    return a.finish({"client_slot": _H2801["SLOT_CLIENT"], "site_slot": _H2801["SLOT_SITE"],
                     "cont_slot": _H2801["SLOT_CONT"],
                     "scan": _H2801["LOCAL_SCAN_ADDRESS"],
                     "replay": _H2801["SEND_REPLAY_ADDRESS"]})


def _make_send_hook_2801():
    return (b"\xe9" + struct.pack("<i", _H2801["SEND_STUB_ADDRESS"]
                                  - (_H2801["SEND_HOOK"] + 5))
            + b"\x90" * (len(_H2801["SEND_ORIGINAL"]) - 5))


def _make_route_stub_2801():
    """Widen the chat-submit first-byte test from '/' to '/' or '.' (2801)."""
    a = _Asm(_H2801["ROUTE_STUB_ADDRESS"])
    a.emit("418a06")                   # mov al, [r14]
    a.emit("24fe")                     # and al, 0xfe   ('/'=0x2f, '.'=0x2e)
    a.emit("3c2e")                     # cmp al, 0x2e
    a.jcc("85", "chat")                # jne chat
    a.jmp("command")
    stub = a.finish({"chat": _H2801["ROUTE_CHAT"],
                     "command": _H2801["ROUTE_COMMAND"]})
    if _H2801["ROUTE_STUB_ADDRESS"] + len(stub) > _H2801["STUB_ADDRESS"] + 0xAC:
        raise ValueError("2801 chat-route stub overruns its .xdata slot")
    return stub


def _make_route_jump_2801():
    jump = relative(b"\xe9", _H2801["ROUTE_HOOK"], _H2801["ROUTE_STUB_ADDRESS"])
    return jump + b"\x90" * (len(_H2801["ROUTE_ORIGINAL"]) - len(jump))


def _make_decline_mark_stub_2801():
    """Set the decline marker when the local display path gets a dot line."""
    h = _H2801
    a = _Asm(h["DECLINE_MARK_STUB_ADDRESS"])
    a.emit("488b842490010000")         # mov rax, [rsp+0x190]  text
    a.emit("80382e")                  # cmp byte [rax], '.'
    a.jcc8("75", "replay")            # jne replay
    a.emit("c605")                    # mov byte [rip+flag], 1
    disp = h["DECLINE_FLAG_ADDRESS"] - (h["DECLINE_MARK_STUB_ADDRESS"] + len(a.code) + 5)
    a.code.extend(struct.pack("<i", disp) + b"\x01")
    a.label("replay")
    a.emit("488b842498010000")         # mov rax, [rsp+0x198]  length
    a.emit("488905")
    a.fixups.append((len(a.code), 4, "len"))
    a.code.extend(b"\x00" * 4)         # mov [len], rax
    a.emit("488d842490010000")         # lea rax, [rsp+0x190]
    a.emit("48898424c0030000")         # mov [rsp+0x3c0], rax (displaced)
    a.jmp("resume")
    return a.finish({"resume": h["DECLINE_MARK_RESUME"],
                     "len": h["DECLINE_LEN_ADDRESS"]})


def _make_decline_call_stub_2801():
    """Call the chain, then forward a declined dot line to the stock chat send."""
    h = _H2801
    a = _Asm(h["DECLINE_CALL_STUB_ADDRESS"])
    a.emit("48893d")
    a.fixups.append((len(a.code), 4, "client"))
    a.code.extend(b"\x00" * 4)         # mov [client], rdi
    a.emit("c605")                    # mov byte [flag], 0
    disp = h["DECLINE_FLAG_ADDRESS"] - (h["DECLINE_CALL_STUB_ADDRESS"] + len(a.code) + 5)
    a.code.extend(struct.pack("<i", disp) + b"\x00")
    a.call("chain")                   # call the chat-submit chain
    a.emit("803d")                    # cmp byte [flag], 0
    disp = h["DECLINE_FLAG_ADDRESS"] - (h["DECLINE_CALL_STUB_ADDRESS"] + len(a.code) + 5)
    a.code.extend(struct.pack("<i", disp) + b"\x00")
    a.jcc("84", "cleanup")            # je cleanup
    a.emit("488b3d")
    a.fixups.append((len(a.code), 4, "client"))
    a.code.extend(b"\x00" * 4)         # mov rdi, [client]
    a.emit("4c8b3d")
    a.fixups.append((len(a.code), 4, "len"))
    a.code.extend(b"\x00" * 4)         # mov r15, [len]
    a.jmp("send")
    a.label("cleanup")
    a.jmp("cleanup_abs")
    return a.finish({"client": h["DECLINE_CLIENT_ADDRESS"],
                     "flag": h["DECLINE_FLAG_ADDRESS"],
                     "len": h["DECLINE_LEN_ADDRESS"],
                     "chain": h["CHAIN"], "send": h["DECLINE_SEND"],
                     "cleanup_abs": h["DECLINE_CLEANUP"]})


def _make_decline_mark_jump_2801():
    h = _H2801
    jump = relative(b"\xe9", h["DECLINE_MARK_HOOK"], h["DECLINE_MARK_STUB_ADDRESS"])
    return jump + b"\x90" * (len(h["DECLINE_MARK_ORIGINAL"]) - len(jump))


def _make_decline_call_jump_2801():
    return relative(b"\xe9", _H2801["DECLINE_CALL_HOOK"],
                    _H2801["DECLINE_CALL_STUB_ADDRESS"])


def _make_dispatch_stub_2801():
    """Make the dispatcher decline dot lines (2801)."""
    a = _Asm(_H2801["DISPATCH_STUB_ADDRESS"])
    a.emit("803a2e")                  # cmp byte [rdx], '.'
    a.jcc8("75", "real")              # jne real
    a.emit("31c0")                   # xor eax, eax
    a.emit("c3")                     # ret
    a.label("real")
    a.emit("4157")                   # push r15
    a.emit("4156")                   # push r14
    a.emit("4155")                   # push r13
    a.jmp("replay")
    return a.finish({"replay": _H2801["DISPATCH_REPLAY"]})


def _make_dispatch_jump_2801():
    h = _H2801
    jump = relative(b"\xe9", h["DISPATCH_HOOK"], h["DISPATCH_STUB_ADDRESS"])
    return jump + b"\x90" * (len(h["DISPATCH_ORIGINAL"]) - len(jump))


def _make_shared_router_2801():
    """Handler return: chain -> chat epilogue, send site -> send cleanup."""
    a = _Asm(_H2801["SHARED_ROUTER_ADDRESS"])
    a.emit("803d")
    a.fixups.append((len(a.code), 4, "site_slot"))
    a.code.extend(b"\x00" * 4 + b"\x00")  # cmp byte [site_slot], 0
    a.jcc8("75", "send")               # jne send
    a.jmp("chat_epilogue")
    a.label("send")
    a.emit("c605")
    a.fixups.append((len(a.code), 4, "site_slot"))
    a.code.extend(b"\x00" * 4 + b"\x00")  # mov byte [site_slot], 0
    a.jmp("send_cleanup")
    return a.finish({"site_slot": _H2801["SLOT_SITE"],
                     "chat_epilogue": _H2801["EPILOGUE"],
                     "send_cleanup": _H2801["SEND_CLEANUP"]})


def _make_trampoline_2801():
    """Divert `.hub` and `.edit` to the shared arm guard."""
    a = _Asm(_H2801["TRAMPOLINE_ADDRESS"])
    a.emit("4883ff04")                 # cmp rdi, 4
    a.jcc8("72", "resume")             # jb resume (the dword read needs 4 bytes)
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or eax, 0x20202020
    a.emit("3d2e687562")               # cmp eax, '.hub'
    a.jcc8("74", "hub_go")             # je hub_go
    a.emit("4883ff05")                 # cmp rdi, 5
    a.jcc8("75", "resume")             # jne resume
    a.emit("3d2e656469")               # cmp eax, '.edi'
    a.jcc8("75", "resume")             # jne resume
    a.jmp("hub_arm_guard")             # keep the line; arm only outside the Hub
    a.label("hub_go")
    a.jmp("hub_guard")
    a.label("resume")
    a.jmp("restore_resume")
    return a.finish({"restore_resume": _h2801_at("resume"),
                     "hub_guard": _h2801_at("hub_guard"),
                     "hub_arm_guard": _h2801_at("hub_arm_guard")})


def _make_clear_stub_2801():
    """`/clearchat` passes through; `/cc` and `/cls` call the stock dispatcher."""
    h = _H2801
    a = _Asm(h["CLEAR_STUB_ADDRESS"])
    a.emit("4883ff0a")                 # cmp rdi, 0xa
    a.jcc8("75", "try_cc")             # jne try_cc
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or
    a.emit("3d2f636c65")               # cmp eax, '/cle'
    a.jcc8("75", "try_cc")             # jne
    a.emit("8b4604")                   # mov eax, [rsi+4]
    a.emit("0d20202020")               # or
    a.emit("3d61726368")               # cmp eax, 'arch'
    a.jcc8("75", "try_cc")             # jne
    a.emit("0fb74608")                 # movzx eax, word [rsi+8]
    a.emit("0d20200000")               # or
    a.emit("663d6174")                 # cmp ax, 'at'
    a.jcc8("74", "pass")               # je pass
    a.label("try_cc")
    a.emit("4883ff03")                 # cmp rdi, 3
    a.jcc8("75", "try_cls")            # jne
    a.emit("0fb706")                   # movzx eax, word [rsi]
    a.emit("0d20200000")               # or
    a.emit("663d2f63")                 # cmp ax, '/c'
    a.jcc8("75", "try_cls")            # jne
    a.emit("0fb64602")                 # movzx eax, byte [rsi+2]
    a.emit("83c820")                   # or eax, 0x20
    a.emit("3c63")                     # cmp al, 'c'
    a.jcc8("74", "alias")              # je alias
    a.label("try_cls")
    a.emit("4883ff04")                 # cmp rdi, 4
    a.jcc8("75", "rewrite")            # jne rewrite
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or
    a.emit("3d2f636c73")               # cmp eax, '/cls'
    a.jcc8("74", "alias")              # je alias
    a.label("rewrite")
    a.emit("c6062e")                   # mov byte [rsi], '.'
    a.label("pass")
    a.jmp("restore_resume")
    a.label("alias")
    a.emit("4889d9")                   # mov rcx, rbx
    a.lea("rdx", "clearchat")
    a.emit("41b80a000000")             # mov r8d, 10
    a.call(h["DISPATCHER"])
    a.jmp("epilogue")
    return a.finish({"restore_resume": _h2801_at("resume"), "epilogue": h["EPILOGUE"],
                     "clearchat": h["CLEARCHAT_STR"]})


def _make_we_stub_2801():
    """`//set`, `//undo`, `//pos1`, `//pos2` (already shifted to one slash)."""
    h = _H2801
    a = _Asm(h["WE_STUB_ADDRESS"])
    a.emit("4883ff04")                 # cmp rdi, 4
    a.jcc8("72", "resume")             # jb resume
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or
    a.emit("3d2f736574")               # cmp eax, '/set'
    a.jcc8("75", "try_undo")           # jne
    a.emit("4883ff04")                 # cmp rdi, 4
    a.jcc8("74", "rewrite")            # je
    a.emit("8a4604")                   # mov al, [rsi+4]
    a.emit("3c20")                     # cmp al, ' '
    a.jcc8("74", "rewrite")            # je
    a.emit("3c09")                     # cmp al, 9
    a.jcc8("74", "rewrite")            # je
    a.jmp("resume")
    a.label("try_undo")
    a.emit("4883ff05")                 # cmp rdi, 5
    a.jcc8("72", "resume")             # jb resume
    a.emit("3d2f756e64")               # cmp eax, '/und'
    a.jcc8("74", "rewrite")            # je (any /undo...)
    a.emit("3d2f706f73")               # cmp eax, '/pos'
    a.jcc8("75", "resume")             # jne resume
    a.emit("4883ff05")                 # cmp rdi, 5
    a.jcc8("75", "resume")             # jne resume
    a.emit("8a4604")                   # mov al, [rsi+4]
    a.emit("0c20")                     # or al, 0x20
    a.emit("3c31")                     # cmp al, '1'
    a.jcc8("74", "rewrite")            # je
    a.emit("3c32")                     # cmp al, '2'
    a.jcc8("75", "resume")             # jne
    a.label("rewrite")
    a.emit("c6062e")                   # mov byte [rsi], '.'
    a.label("resume")
    a.emit("4889f0")                   # mov rax, rsi
    a.emit("4889fa")                   # mov rdx, rdi
    a.jmp("resume_abs")
    return a.finish({"resume_abs": h["RESUME"]})


def _make_router_2801(routing=ROUTING_LOCAL):
    """`/replace`, `/copy`, `/paste` (shifted from `//...`) go to the dot path."""
    h = _H2801
    a = _Asm(h["REPLACE_STUB_ADDRESS"])
    a.emit("4889c6")                   # mov rsi, rax   (replayed original)
    a.emit("4889d7")                   # mov rdi, rdx
    if routing == ROUTING_SERVER:
        a.jmp("resume")
        return a.finish({"resume": h["REPLACE_RESUME"]})
    if routing != ROUTING_LOCAL:
        raise ValueError(f"unknown WorldEdit routing: {routing!r}")
    a.emit("83ff05")                  # cmp edi, 5 (length < 4G, same flags)
    a.jcc8("72", "resume")             # jb resume
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or
    a.emit("3d2f636f70")               # cmp eax, '/cop'
    a.jcc8("74", "copy")               # je
    a.emit("3d2f706173")               # cmp eax, '/pas'
    a.jcc8("74", "paste")              # je
    a.emit("3d2f726570")               # cmp eax, '/rep'
    a.jcc8("75", "resume")             # jne
    a.emit("83ff08")                  # cmp edi, 8
    a.jcc8("72", "resume")             # jb
    a.emit("8b4604")                   # mov eax, [rsi+4]
    a.emit("0d20202020")               # or
    a.emit("3d6c616365")               # cmp eax, 'lace'
    a.jcc8("75", "resume")             # jne
    a.jmp("hit")
    a.label("copy")
    a.emit("8a4604")                   # mov al, [rsi+4]
    a.emit("0c20")                     # or al, 0x20
    a.emit("3c79")                     # cmp al, 'y'
    a.jcc8("75", "resume")             # jne
    a.jmp("hit")
    a.label("paste")
    a.emit("83ff06")                  # cmp edi, 6
    a.jcc8("72", "resume")             # jb
    a.emit("0fb74604")                 # movzx eax, word [rsi+4]
    a.emit("660d2020")                 # or ax, 0x2020
    a.emit("663d7465")                 # cmp ax, 'te'
    a.jcc8("75", "resume")             # jne
    a.label("hit")
    a.emit("c6062e")                   # mov byte [rsi], '.'
    a.jmp("chat")
    a.label("resume")
    # The token comparisons load eax from [rsi]; the chain resumes at
    # ``mov rcx,rbx ; mov rdx,rax`` and would dispatch the clobbered value as
    # the text pointer.  Restore rax from rsi (the text pointer) first - on
    # 2001 hub-speed's call-site stub happened to repair rdx, but this chain
    # must be correct on its own.
    a.emit("4889f0")                   # mov rax, rsi
    a.jmp("resume_abs")
    return a.finish({"resume_abs": h["REPLACE_RESUME"], "chat": h["CHAT_PATH"]})


def _make_spawn_stub_2801():
    """Teleport to the stored spawn point with the /hub facing (2801 field subset).

    Only the fields whose 2801 offsets are proved are reset; the extra
    2001-state zeroing is left unported (documented in commands-anchors.md).
    The /hub facing (yaw +pi/2, pitch 0) is the user's "make /spawn actually rotate
    the same way as our /hub does" (2026-12-30). The stub is written to fit the
    .idata run it shares with the /gold jump (0x65 bytes to the next helper piece):
    the position copy goes through rax/ecx, the velocity and the pitch through one
    zeroed eax - 0x5E bytes where the old stub without the facing was 0x60.
    """
    h = _H2801
    a = _Asm(h["SPAWN_STUB_ADDRESS"])
    a.emit("488b83" + struct.pack("<I", h["SPAWN"]).hex())           # mov rax, [rbx+SPAWN]   (x, y)
    a.emit("8b8b" + struct.pack("<I", h["SPAWN_Z"]).hex())           # mov ecx, [rbx+SPAWN_Z]
    a.emit("488983" + struct.pack("<I", h["POSITION"]).hex())        # mov [rbx+POSITION], rax
    a.emit("898b" + struct.pack("<I", h["POSITION"] + 8).hex())      # mov [rbx+POSITION+8], ecx
    a.emit("488983" + struct.pack("<I", h["PREVIOUS"]).hex())        # mov [rbx+PREVIOUS], rax
    a.emit("898b" + struct.pack("<I", h["PREVIOUS"] + 8).hex())      # mov [rbx+PREVIOUS+8], ecx
    a.emit("31c0")                                                   # xor eax, eax
    a.emit("488983" + struct.pack("<I", h["VELOCITY"]).hex())        # mov [rbx+VELOCITY], rax
    a.emit("8983" + struct.pack("<I", h["VELOCITY"] + 8).hex())      # mov [rbx+VELOCITY+8], eax
    a.emit("c783" + struct.pack("<I", h["YAW"]).hex() + "db0fc93f")  # mov dword [rbx+YAW], pi/2
    a.emit("8983" + struct.pack("<I", h["PITCH"]).hex())             # mov [rbx+PITCH], eax   (0)
    a.emit("4889d9")                   # mov rcx, rbx
    a.lea("rdx", "msg_spawn")
    a.emit("41b8" + struct.pack("<I", len(_H2801_MSG["msg_spawn"])).hex())
    a.call(h["PRINTER"])
    a.jmp("epilogue")
    return a.finish({"msg_spawn": _H2801["HELPER_DATA_ADDRESS"] + _H2801_DATA["msg_spawn"],
                     "epilogue": h["EPILOGUE"]})


def _make_gold_jump_2801():
    """The .idata gold slot: jump to the real gold code in the helper."""
    at = _H2801["SPAWN_STUB_ADDRESS"] + len(_make_spawn_stub_2801())
    return b"\xe9" + struct.pack("<i", _h2801_at("gold") - (at + 5))


def _make_hook_jump_2801():
    h = _H2801
    return b"\xe9" + struct.pack("<i", h["STUB_ADDRESS"] - (h["HOOK"] + 5))


def _make_replace_jump_2801():
    h = _H2801
    jump = b"\xe9" + struct.pack("<i", h["REPLACE_STUB_ADDRESS"] - (h["REPLACE_HOOK"] + 5))
    return jump + b"\x90" * (len(h["REPLACE_ORIGINAL"]) - len(jump))


def _make_tick_jump_2801():
    h = _H2801
    at = h["TICK_HOOK"]
    jump = b"\xe9" + struct.pack("<i", _h2801_at("tick") - (at + 5))
    return jump + b"\x90" * (len(h["TICK_ORIGINAL"]) - len(jump))


_MISS_ROUTER_2801 = _make_miss_router_2801()
_SEND_REPLAY_2801 = _make_send_replay_2801()
_SEND_STUB_2801 = _make_send_stub_2801()
_ROUTE_STUB_2801 = _make_route_stub_2801()
_DECLINE_MARK_STUB_2801 = _make_decline_mark_stub_2801()
_DECLINE_CALL_STUB_2801 = _make_decline_call_stub_2801()
_DISPATCH_STUB_2801 = _make_dispatch_stub_2801()
_SHARED_ROUTER_2801 = _make_shared_router_2801()

