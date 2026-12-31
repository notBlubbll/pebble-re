"""Client-side /summon for the 2026121602 client (mob + critter spawn + sim sync).

The 1602 client removed the 1207 /summon command and its mob-name table, but
its local mob simulation still spawns mobs through 0x140cd6670:

    rcx = client+0x400   (mob container; Vec cap/ptr/len at +0x410/+0x418/+0x420)
    rdx = client+0x29c0  (mob registry/context passed by the engine spawners)
    r8d = mob kind       (0..26, the 1602 monster enum)
    r9  = pointer to 3 floats (x, y, z)

This mod hooks the connected chat path right after the existing .tp / .god /
.speed hooks (0x14003fb7c, original `mov rcx,r15; mov rdx,rdi`).  It accepts
`.s <mob> [args...]` (which is also what slash-prefix turns `/summon ...`
into) when <mob> is a 1602 mob name (case-insensitive) or a decimal kind
0..26.  Anything else (notably `.s item ...`) continues to the original code.
On a match it spawns the mob 1.5 units east/south of the player and sends the
reserved ping nonce 0x53594E43 ("SYNC"), which asks the local server to make
this client the realm's mob-sim authority so the new mob is included in the
next mob_frame relay.

The 1602 client also keeps the separate 0x3b8-byte critter/pig collection
(manager at client+0x778, Vec cap/ptr/len at +0x790/+0x798/+0x7a0, records at
0x140c9ded0(client+0x778, kind, &pos)).  Its kinds 3..8 are the classic
pig / skeleton / red_skeleton / goblin / mage / goblin_mage plus the new
horse and deer.  The same `.s` / `/summon` command accepts those names too;
they spawn locally through 0x140c9ded0 instead of the mob spawner.  Table
entries carry kind | 0x80 to select the critter path.

The stub lives in the zero run inside .rdata at 0x14262e120 (after the
styled-chat stub) and the name table at 0x14266a3c0.  .rdata is marked
executable by the styled-chat-format mod; memory mode maps the patched page
RWX.  Exact 2026121602 build only (SHA-256 ddda...23bd).

Build 2001 (this file's ``BUILDS["2001"]`` table, assembled below) has no
dedicated chat hook: slash-prefix's pre-dispatch local-command table owns the
entry and this mod claims rows 5 (``summon``) and 6 (``s``).  The 2001
handler spawns through 0x140abbf00 (client+0x4c0 container, client+0xfbf0
registry, position client+0x19d9c), sends the Ping discriminant 0x69 with the
same SYNC nonce through 0x140fc7220 (client+0x6b08); critter names spawn
through 0x140a889a0 (manager client+0x18ab8, kinds 3..8).  Build 2103
(``BUILDS["2103"]``) re-links the same handler: 0x140b8d950
(client+0x4c0 / client+0xf820 / client+0x19d3c), 0x1407a1af0
(client+0x6a48), and the critter spawner 0x140b57440 (client+0x186e8).
See docs/builds/2001/mob-spawn.md and docs/builds/2103/mob-spawn.md.

Build 2801 (``BUILDS["2801"]``) re-links the same local-command handler:
mob spawner 0x1411bac70 (client+0x4c0 container / client+0x10af0 registry /
position client+0x1bc50), send 0x141514a50 (client+0x3ec0 connection, Ping
discriminant 0x85), critter spawner 0x14213d410 (manager client+0x19b68).
The 2801 critter kinds are shifted by +0x3F (3 -> 0x42 ... 8 -> 0x47), so the
2801 name table encodes ``0x80 | kind`` with the shifted kinds.  Rows and
routers come from slash-prefix's 2801 table.  The 2801 native hook is parked
(no confirmed chat-chain site); see docs/builds/2801/pins-styled.md.
"""
import hashlib
import struct

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
HOOK = 0x14003FB7C
ORIGINAL = bytes.fromhex("4c89f94889fa")  # mov rcx,r15 ; mov rdx,rdi
RESUME = 0x14003FB82
STUB_ADDRESS = 0x14262E120
TABLE_ADDRESS = 0x14266A3C0
SPAWN = 0x140CD6670
SPAWN_CRITTER = 0x140C9DED0
CRITTER_MANAGER_OFFSET = 0x778
SEND = 0x1406BF720
EPILOGUE = 0x140046DB7
SUMMON_SYNC_NONCE = 0x53594E43
PING_VARIANT = 0x56
CONTAINER_OFFSET = 0x400
REGISTRY_OFFSET = 0x29C0
CONNECTION_OFFSET = 0x41F0
POSITION_OFFSET = 0x14550

NAMES = (
    (0, "sneak_bomb"), (1, "sneak_stone"), (2, "sneak_redshell"),
    (3, "sneak_greenshell"), (4, "jelly"), (5, "fire_jelly"),
    (6, "water_jelly"), (7, "gold_jelly"), (8, "sneak"),
    (8, "sneak_chest"), (9, "ghost"), (10, "lava_monster"),
    (11, "skull"), (12, "fire_bat"), (13, "potted_bitebloom"),
    (14, "bitebloom"), (15, "potling"), (16, "angler"),
    (17, "angler_pup"), (18, "flying_fish"), (19, "peeper"),
    (20, "bounder"), (21, "thornback"), (22, "lurker"),
    (23, "spiderling"), (24, "gazer"), (25, "bat"), (26, "paintling"),
)

# Separate critter collection (client+0x778) kinds 3..8.
CRITTER_NAMES = (
    (3, "pig"), (4, "skeleton"), (4, "red_skeleton"), (5, "goblin"),
    (6, "mage"), (6, "goblin_mage"), (7, "horse"), (8, "deer"),
)

# Existing prefix: input parsing + mob-name table lookup (ends at 0x14262e26e).
_PREFIX = bytes.fromhex(
    "4883ff040f829b01000041803f2e0f8591010000418a47010c203c730f8583010000418a47023c2074083c090f8573010000"
    "498d77034d8d0c3f4c39ce0f83620100008a063c2074043c09750548ffc6ebe84889f24c39ca730f8a023c2074093c097405"
    "48ffc2ebec4829f24885d20f84300100000fb60683e83083f80977344531db4889d14989f0410fb60083e83083f8090f870c"
    "010000456bdb0a4101c349ffc048ffc975e14183fb1a0f87f3000000eb514c8d0525010000909090410fb60885c90f84db00"
    "00004839d1752b4989f14d8d5002450fb619453a1a74094183cb20453a1a751249ffc149ffc248ffc975e3450fb65801eb0b"
    "410fb6084d8d440802ebb94883ec204c8b942490000000b80000c03f660f6ed8f3410f108250450100f30f58c3f30f110424"
    "f3410f108a54450100f30f114c2404f3410f109258450100f30f58d3f30f11542408"
)
_OLD_FALLBACK = 0x14262E2C5


def make_table(critter_shift=0):
    """The name table; 2801 shifts the critter kinds by +0x3F (3 -> 0x42)."""
    table = bytearray()
    for kind, name in NAMES:
        raw = name.encode("ascii")
        table += bytes((len(raw), kind)) + raw
    for kind, name in CRITTER_NAMES:
        raw = name.encode("ascii")
        kind = (kind + critter_shift) & 0x7F
        table += bytes((len(raw), 0x80 | kind)) + raw
    table += b"\x00"
    return bytes(table)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def _build_stub(address=STUB_ADDRESS):
    if address != STUB_ADDRESS:
        raise ValueError("summon stub is assembled for the fixed .rdata cave")
    code = bytearray(_PREFIX)
    # Fix the table lookup lea and all branches that jumped to the old
    # fallthrough at 0x14262e2c5 (the appended critter block moved it).
    table_disp = TABLE_ADDRESS - (STUB_ADDRESS + 0xb4 + 7)
    struct.pack_into("<i", code, 0xb4 + 3, table_disp)
    for offset, target in (
        (0x04, _OLD_FALLBACK), (0x0e, _OLD_FALLBACK), (0x1c, _OLD_FALLBACK),
        (0x2c, _OLD_FALLBACK), (0x3d, _OLD_FALLBACK), (0x6f, _OLD_FALLBACK),
        (0x93, _OLD_FALLBACK), (0xac, _OLD_FALLBACK), (0xc4, _OLD_FALLBACK),
    ):
        # Each is a 6-byte 0f 8x rel32 branch in the prefix.
        rel = struct.unpack_from("<i", code, offset + 2)[0]
        if STUB_ADDRESS + offset + 6 + rel != target:
            raise ValueError(f"unexpected prefix branch at {STUB_ADDRESS + offset:#x}")
    # The old fallthrough address is only known after the appended code is
    # laid out; placeholder offsets are patched at the end.
    old_fallback_offsets = (0x04, 0x0e, 0x1c, 0x2c, 0x3d, 0x6f, 0x93, 0xac, 0xc4)

    def addr():
        return STUB_ADDRESS + len(code)

    def emit(raw):
        code.extend(raw)

    # lea r9, [rsp] ; test r11b, 0x80 ; jnz critter
    emit(bytes.fromhex("4c8d0c24"))
    emit(bytes.fromhex("41f6c380"))
    jnz_at = addr()
    emit(b"\x75\x00")
    # mob path
    emit(bytes.fromhex("498d8a00040000"))  # lea rcx, [r10+0x400]
    emit(bytes.fromhex("498d92c0290000"))  # lea rdx, [r10+0x29c0]
    emit(bytes.fromhex("4589d8"))          # mov r8d, r11d
    emit(relative(b"\xe8", addr(), SPAWN))
    jmp_at = addr()
    emit(b"\xeb\x00")
    critter_addr = addr()
    code[jnz_at - STUB_ADDRESS + 1] = critter_addr - (jnz_at + 2)
    # critter path: 0x140c9ded0(client+0x778, kind & 0x7f, &pos)
    emit(bytes.fromhex("498d8a78070000"))  # lea rcx, [r10+0x778]
    emit(bytes.fromhex("4489da"))          # mov edx, r11d
    emit(bytes.fromhex("83e27f"))          # and edx, 0x7f
    emit(bytes.fromhex("4d89c8"))          # mov r8, r9
    emit(relative(b"\xe8", addr(), SPAWN_CRITTER))
    after_addr = addr()
    code[jmp_at - STUB_ADDRESS + 1] = after_addr - (jmp_at + 2)
    # shared epilogue + SYNC ping
    emit(bytes.fromhex("4883c420"))          # add rsp, 0x20
    emit(bytes.fromhex("4c8b542470"))        # mov r10, [rsp+0x70]
    emit(bytes.fromhex("4883ec20"))          # sub rsp, 0x20
    emit(bytes.fromhex("48c7042456000000"))  # mov qword [rsp], 0x56
    emit(bytes.fromhex("48b8434e595300000000"))  # movabs rax, 0x53594e43
    emit(bytes.fromhex("4889442408"))        # mov [rsp+8], rax
    emit(bytes.fromhex("488d1424"))          # lea rdx, [rsp]
    emit(bytes.fromhex("498d8af0410000"))    # lea rcx, [r10+0x41f0]
    emit(relative(b"\xe8", addr(), SEND))
    emit(bytes.fromhex("4883c420"))          # add rsp, 0x20
    emit(relative(b"\xe9", addr(), EPILOGUE))
    fallback = addr()
    emit(bytes.fromhex("4c89f9"))            # mov rcx, r15
    emit(bytes.fromhex("4889fa"))            # mov rdx, rdi
    emit(relative(b"\xe9", addr(), RESUME))
    for offset in old_fallback_offsets:
        disp = fallback - (STUB_ADDRESS + offset + 6)
        struct.pack_into("<i", code, offset + 2, disp)
    return bytes(code)


STUB = _build_stub(STUB_ADDRESS)


def make_stub(address=STUB_ADDRESS):
    if address != STUB_ADDRESS:
        raise ValueError("summon stub is assembled for the fixed .rdata cave")
    return STUB


def make_hook_jump(address=STUB_ADDRESS):
    jump = relative(b"\xe9", HOOK, address)
    return jump + b"\x90" * (len(ORIGINAL) - len(jump))


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    import pefile
    pe = pefile.PE(data=bytes(source), fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    table = make_table()
    cave = pe.get_offset_from_rva(STUB_ADDRESS - IMAGE_BASE)
    table_off = pe.get_offset_from_rva(TABLE_ADDRESS - IMAGE_BASE)
    if source[cave:cave + len(STUB)] != bytes(len(STUB)):
        raise ValueError("expected empty .rdata padding is unavailable")
    if source[table_off:table_off + len(table)] != bytes(len(table)):
        raise ValueError("expected empty .rdata table space is unavailable")
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original chat hook instructions")
    result = bytearray(source)
    result[cave:cave + len(STUB)] = STUB
    result[table_off:table_off + len(table)] = table
    result[hook:hook + len(ORIGINAL)] = make_hook_jump()
    return bytes(result)


# --------------------------------------------------------------------------- #
# Build 2001
#
# The 2001 chat chain has no per-command hook of its own: slash-prefix owns a
# pre-dispatch local-command table and every local command claims a row there
# (see `slash_prefix_1207.LOCAL_ROWS`).  The handler runs with
# rsi = text, rdi = length, rbx = client, exactly like the 1602 stub's fields
# but in different registers, so this is a separate stub.
#
# Everything the 2001 stub calls was re-derived for this port:
#   spawn 0x140ABBF00 (client+0x4C0 container, client+0xFBF0 registry,
#         kind, &pos) - caller 0x14013D3C3 does
#         `lea rcx,[rbx+0x4c0]; lea rdx,[rbx+0xfbf0]; mov r8d,edi; mov r9,r14`
#         right before `call 0x140abbf00`, and reads the Vec back at
#         [rbx+0x4d8]/[rbx+0x4e0];
#   send  0x140FC7220 (client+0x6B08 connection);
#   position client+0x19D9C (x/y/z) - same offset as back-command's table.
# The Ping discriminant is 0x69: the 2001 ClientMessage arm list has
# `102:ping` and discriminant = arm + 3 (docs/builds/2001/
# protocol-formats-saves.md section 3), and the sender's two special-cased
# discriminants (0x3C/0x56 in 1602) are 0x4F/0x69 in 2001.  The SYNC nonce is
# the server-side constant 0x53594E43, unchanged.
# --------------------------------------------------------------------------- #
_2001_SHA256 = "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816"
_2001_STUB = 0x14270FF80          # rdata_block + 0x257 (1602 slot offset)
_2001_TABLE = 0x142E0AE97         # rdata_summon_table + 0xB
_2001_SPAWN = 0x140ABBF00
_2001_SEND = 0x140FC7220
_2001_CONTAINER = 0x4C0
_2001_REGISTRY = 0xFBF0
_2001_POSITION = 0x19D9C
_2001_CONNECTION = 0x6B08
_2001_PING = 0x69

from .slash_prefix_1207 import (  # noqa: E402
    LOCAL_ROWS as _SLASH_LOCAL_ROWS,
    MISS_ROUTER_ADDRESS as _2001_MISS_ROUTER,
    SHARED_ROUTER_ADDRESS as _2001_SHARED_ROUTER,
)


def _build_handler(address, v):
    """One local-command handler: parse `.s`/`.summon`, spawn one mob, send SYNC ping.

    Entry contract (slash-prefix local-command scan): rsi = text pointer,
    rdi = text length, rbx = client.  rax/rcx/rdx/r8-r11 are scratch; the scan
    guarantees the command prefix matched and is followed by end/space/tab.
    A non-match restores rsi/rdi and jumps to the miss router (the stored
    continuation), a match spawns, pings and jumps to the shared router.
    `v` is the build's constant map (see `_values_2001` / `_values_2103`).
    """
    if address != v["STUB"]:
        raise ValueError("summon stub is assembled for its build's .rdata cave")
    from .slash_prefix_1207 import _Asm

    a = _Asm(address)
    a.emit("56")                          # push rsi (text)
    a.emit("57")                          # push rdi (length)
    a.emit("4883ff02")                    # cmp rdi, 2
    a.jcc("82", "miss")                   # jb miss
    a.emit("4c8d4601")                    # lea r8, [rsi+1]
    a.emit("4989f9")                      # mov r9, rdi
    a.emit("49ffc9")                      # dec r9
    a.label("word")
    a.emit("4d85c9")                     # test r9, r9
    a.jcc("84", "miss")                   # jz miss
    a.emit("418a00")                      # mov al, [r8]
    a.emit("49ffc0")                      # inc r8
    a.emit("49ffc9")                      # dec r9
    a.emit("3c20")                        # cmp al, ' '
    a.jcc8("74", "spaces")                # je spaces
    a.emit("3c09")                        # cmp al, 9
    a.jcc8("74", "spaces")                # je spaces
    a.jcc8("eb", "word")                  # jmp word (short back)
    a.label("spaces")
    a.emit("4d85c9")                     # test r9, r9
    a.jcc("84", "miss")                   # jz miss
    a.emit("418a00")                      # mov al, [r8]
    a.emit("3c20")                        # cmp al, ' '
    a.jcc8("74", "skip")                  # je skip
    a.emit("3c09")                        # cmp al, 9
    a.jcc8("75", "token")                 # jne token
    a.label("skip")
    a.emit("49ffc0")                      # inc r8
    a.emit("49ffc9")                      # dec r9
    a.jcc8("eb", "spaces")                # jmp spaces (short back)
    a.label("token")
    a.emit("4d89c2")                      # mov r10, r8
    a.emit("31c9")                        # xor ecx, ecx
    a.label("toklen")
    a.emit("4c39c9")                      # cmp rcx, r9
    a.jcc("83", "tokdone")                # jae tokdone
    a.emit("418a0408")                    # mov al, [r8+rcx]
    a.emit("3c20")                        # cmp al, ' '
    a.jcc8("74", "tokdone")               # je tokdone
    a.emit("3c09")                        # cmp al, 9
    a.jcc8("74", "tokdone")               # je tokdone
    a.emit("48ffc1")                      # inc rcx
    a.jcc8("eb", "toklen")                # jmp toklen (short back)
    a.label("tokdone")
    a.emit("4885c9")                      # test rcx, rcx
    a.jcc("84", "miss")                   # jz miss
    a.emit("410fb602")                    # movzx eax, byte [r10]
    a.emit("83e830")                      # sub eax, '0'
    a.emit("83f809")                      # cmp eax, 9
    a.jcc("87", "names")                  # ja names
    a.emit("4531db")                      # xor r11d, r11d
    a.emit("31d2")                        # xor edx, edx
    a.label("num")
    a.emit("4839ca")                      # cmp rdx, rcx
    a.jcc("83", "numdone")                # jae numdone
    a.emit("410fb60412")                  # movzx eax, byte [r10+rdx]
    a.emit("83e830")                      # sub eax, '0'
    a.emit("83f809")                      # cmp eax, 9
    a.jcc("87", "miss")                   # ja miss
    a.emit("456bdb0a")                    # imul r11d, r11d, 10
    a.emit("4101c3")                      # add r11d, eax
    a.emit("48ffc2")                      # inc rdx
    a.jcc8("eb", "num")                   # jmp num (short back)
    a.label("numdone")
    a.emit("4183fb1a")                    # cmp r11d, 0x1a
    a.jcc("87", "miss")                   # ja miss
    a.jmp("spawn")
    a.label("names")
    a.lea("r8", "table")                  # lea r8, [rip+table]
    a.label("entry")
    a.emit("410fb600")                    # movzx eax, byte [r8]
    a.emit("85c0")                        # test eax, eax
    a.jcc("84", "miss")                   # jz miss (terminator)
    a.emit("4839c8")                      # cmp rax, rcx
    a.jcc("85", "next")                   # jne next
    a.emit("31d2")                        # xor edx, edx
    a.label("cmp")
    a.emit("4839ca")                      # cmp rdx, rcx
    a.jcc("83", "match")                  # jae match
    a.emit("458a0c12")                    # mov r9b, [r10+rdx]
    a.emit("453a4c1002")                  # cmp r9b, [r8+rdx+2]
    a.jcc8("74", "cmpnext")               # je cmpnext
    a.emit("4180c920")                    # or r9b, 0x20
    a.emit("453a4c1002")                  # cmp r9b, [r8+rdx+2]
    a.jcc("85", "next")                   # jne next
    a.label("cmpnext")
    a.emit("48ffc2")                      # inc rdx
    a.jcc8("eb", "cmp")                   # jmp cmp (short back)
    a.label("match")
    a.emit("450fb65801")                  # movzx r11d, byte [r8+1]
    a.label("spawn")
    a.emit("4883ec20")                    # sub rsp, 0x20 (pos + ping buffer)
    a.emit("f30f1083" + struct.pack("<I", v["POSITION"]).hex())      # movss xmm0,[rbx+pos.x]
    a.emit("b80000c03f")                  # mov eax, 0x3fc00000 (1.5f)
    a.emit("660f6ec8")                    # movd xmm1, eax
    a.emit("f30f58c1")                    # addss xmm0, xmm1
    a.emit("f30f110424")                  # movss [rsp], xmm0
    a.emit("f30f1083" + struct.pack("<I", v["POSITION"] + 4).hex())  # movss xmm0,[rbx+pos.y]
    a.emit("f30f11442404")                # movss [rsp+4], xmm0
    a.emit("f30f1083" + struct.pack("<I", v["POSITION"] + 8).hex())  # movss xmm0,[rbx+pos.z]
    a.emit("f30f58c1")                    # addss xmm0, xmm1
    a.emit("f30f11442408")                # movss [rsp+8], xmm0
    a.emit("41f6c380")                    # test r11b, 0x80 (critter table entry)
    a.jcc("84", "mob")                    # jz mob
    a.emit("4183e37f")                    # and r11d, 0x7f
    a.emit("488d8b" + struct.pack("<I", v["CRITTER_MANAGER"]).hex())  # lea rcx,[rbx+manager]
    a.emit("4489da")                      # mov edx, r11d
    a.emit("4989e0")                      # mov r8, rsp
    a.call(v["CRITTER_SPAWN"])
    a.jmp("ping")
    a.label("mob")
    a.emit("488d8b" + struct.pack("<I", v["CONTAINER"]).hex())       # lea rcx,[rbx+0x4c0]
    a.emit("488d93" + struct.pack("<I", v["REGISTRY"]).hex())        # lea rdx,[rbx+0xfbf0]
    a.emit("4589d8")                     # mov r8d, r11d
    a.emit("4989e1")                     # mov r9, rsp
    a.call(v["SPAWN"])
    a.label("ping")
    a.emit("48c70424" + struct.pack("<I", v["PING"]).hex())  # mov qword [rsp], Ping
    a.emit("48b8434e595300000000")        # movabs rax, 0x53594e43 (SYNC)
    a.emit("4889442408")                  # mov [rsp+8], rax
    a.emit("488d8b" + struct.pack("<I", v["CONNECTION"]).hex())     # lea rcx,[rbx+0x6b08]
    a.emit("488d1424")                    # lea rdx, [rsp]
    a.call(v["SEND"])
    a.emit("4883c420")                    # add rsp, 0x20
    a.emit("5f")                          # pop rdi
    a.emit("5e")                          # pop rsi
    a.jmp("shared")
    a.label("next")
    a.emit("4901c0")                     # add r8, rax
    a.emit("4983c002")                    # add r8, 2
    a.jmp("entry")
    a.label("miss")
    a.emit("5f")                          # pop rdi
    a.emit("5e")                          # pop rsi
    a.jmp("miss_router")
    return a.finish({"table": v["TABLE"],
                     "shared": v["SHARED_ROUTER"],
                     "miss_router": v["MISS_ROUTER"]})


def _values_2001():
    return {"STUB": _2001_STUB, "TABLE": _2001_TABLE, "SPAWN": _2001_SPAWN,
            "SEND": _2001_SEND, "CONTAINER": _2001_CONTAINER,
            "REGISTRY": _2001_REGISTRY, "POSITION": _2001_POSITION,
            "CONNECTION": _2001_CONNECTION, "PING": _2001_PING,
            "CRITTER_SPAWN": 0x140A889A0, "CRITTER_MANAGER": 0x18AB8,
            "SHARED_ROUTER": _2001_SHARED_ROUTER,
            "MISS_ROUTER": _2001_MISS_ROUTER}


# --------------------------------------------------------------------------- #
# Build 2103 - the same local-command handler, re-linked.  Rows and routers come
# from slash-prefix's 2103 table (the chain port owns them).
# --------------------------------------------------------------------------- #
_2103_SHA256 = "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada"
_2103_STUB = 0x142EC3C68          # rdata_block + 0x257
_2103_TABLE = 0x142EC5793         # rdata_summon_table + 0xB
_2103_SPAWN = 0x140B8D950         # src/world.rs:366
_2103_SEND = 0x1407A1AF0
_2103_CONTAINER = 0x4C0
_2103_REGISTRY = 0xF820
_2103_POSITION = 0x19D3C
_2103_CONNECTION = 0x6A48
_2103_PING = 0x69


def _values_2103():
    from . import builds
    from . import slash_prefix_1207 as slash

    table = builds.mod_table(slash, "2103", "slash-prefix")
    if table is None:
        raise ValueError("slash-prefix has no 2103 table")
    return {"STUB": _2103_STUB, "TABLE": _2103_TABLE, "SPAWN": _2103_SPAWN,
            "SEND": _2103_SEND, "CONTAINER": _2103_CONTAINER,
            "REGISTRY": _2103_REGISTRY, "POSITION": _2103_POSITION,
            "CONNECTION": _2103_CONNECTION, "PING": _2103_PING,
            "CRITTER_SPAWN": 0x140B57440, "CRITTER_MANAGER": 0x186E8,
            "SHARED_ROUTER": table.SHARED_ROUTER_ADDRESS,
            "MISS_ROUTER": table.MISS_ROUTER_ADDRESS}


_STUB_2001 = _build_handler(_2001_STUB, _values_2001())
_STUB_2103 = _build_handler(_2103_STUB, _values_2103())

# --------------------------------------------------------------------------- #
# Build 2301 - the same local-command handler, re-linked.  Rows and routers come
# from slash-prefix's 2301 table (the chain port owns them).
# --------------------------------------------------------------------------- #
_2301_SHA256 = "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9"
_2301_STUB = 0x142ED5570          # rdata_block + 0x257
_2301_TABLE = 0x142E3969B         # rdata_summon_table + 0xB
_2301_SPAWN = 0x140AEB110         # src/world.rs (identical prologue to 2103)
_2301_SEND = 0x14079E380
_2301_CONTAINER = 0x4C0
_2301_REGISTRY = 0x3A80           # `lea rdx,[rbx+0x3A80]` at the spawn/drop callsite
_2301_POSITION = 0x19EF4          # player block +0x1B8
_2301_CONNECTION = 0xB258         # `lea rax,[rdx+0xB258]` in the creative inventory
_2301_PING = 0x69                # inherited; the 2301 ClientMessage enum is the
                                 # protocol port's pin (not re-derived here)


def _values_2301():
    from . import builds
    from . import slash_prefix_1207 as slash

    table = builds.mod_table(slash, "2301", "slash-prefix")
    if table is None:
        raise ValueError("slash-prefix has no 2301 table")
    return {"STUB": _2301_STUB, "TABLE": _2301_TABLE, "SPAWN": _2301_SPAWN,
            "SEND": _2301_SEND, "CONTAINER": _2301_CONTAINER,
            "REGISTRY": _2301_REGISTRY, "POSITION": _2301_POSITION,
            "CONNECTION": _2301_CONNECTION, "PING": _2301_PING,
            "CRITTER_SPAWN": 0x140AB6BC0, "CRITTER_MANAGER": 0x18910,
            "SHARED_ROUTER": table.SHARED_ROUTER_ADDRESS,
            "MISS_ROUTER": table.MISS_ROUTER_ADDRESS}


_STUB_2301 = _build_handler(_2301_STUB, _values_2301())

# --------------------------------------------------------------------------- #
# Build 2801 - the same local-command handler, re-linked.  Rows and routers
# come from slash-prefix's 2801 table.  Mob kinds are unchanged (the 2801 mob
# spawner switches on 0x1a, 0, 8, 9, ...); critter kinds moved +0x3F
# (0x14213D410: `kind >= 0x3f ? kind - 0x3f : 0x11`, 3 -> 0x42 .. 8 -> 0x47),
# so this build's name table encodes 0x80 | (kind + 0x3F).
# --------------------------------------------------------------------------- #
_2801_SHA256 = "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2"
_2801_STUB = 0x1437455E8          # rdata_block 0x143745391 + 0x257
_2801_TABLE = 0x14372E243         # rdata_summon_table 0x14372E238 + 0xB
_2801_SPAWN = 0x1411BAC70
_2801_SEND = 0x141514A50           # message 0x150 bytes; offsets 0x5f40 -> 0x2f80,
                                    # 0xbed3 -> 0xd389 inside it
_2801_CONTAINER = 0x4C0
_2801_REGISTRY = 0x10AF0          # 2301 0x3A80
_2801_POSITION = 0x1BC50          # 2301 0x19EF4
_2801_CONNECTION = 0x3EC0         # 2301 0xB258
_2801_PING = 0x85                  # ClientMessage arm 130 (`ping`) + 3; decoded from the
                                    # serializer arm table 0x14372FC1C at 0x141ED9992
_2801_CRITTER_SPAWN = 0x14213D410
_2801_CRITTER_MANAGER = 0x19B68   # 2301 0x18910
_2801_CRITTER_SHIFT = 0x3F


def _make_table_2801():
    return make_table(_2801_CRITTER_SHIFT)


def _values_2801():
    from . import builds
    from . import slash_prefix_1207 as slash

    table = builds.mod_table(slash, "2801", "slash-prefix")
    if table is None:
        raise ValueError("slash-prefix has no 2801 table")
    return {"STUB": _2801_STUB, "TABLE": _2801_TABLE, "SPAWN": _2801_SPAWN,
            "SEND": _2801_SEND, "CONTAINER": _2801_CONTAINER,
            "REGISTRY": _2801_REGISTRY, "POSITION": _2801_POSITION,
            "CONNECTION": _2801_CONNECTION, "PING": _2801_PING,
            "CRITTER_SPAWN": _2801_CRITTER_SPAWN,
            "CRITTER_MANAGER": _2801_CRITTER_MANAGER,
            "SHARED_ROUTER": table.SHARED_ROUTER_ADDRESS,
            "MISS_ROUTER": table.MISS_ROUTER_ADDRESS}


_STUB_2801 = _build_handler(_2801_STUB, _values_2801())

BUILDS = {
    "2801": {
        "SOURCE_SHA256": _2801_SHA256,
        "STUB_ADDRESS": _2801_STUB,
        "STUB": _STUB_2801,
        "TABLE_ADDRESS": _2801_TABLE,
        "SPAWN": _2801_SPAWN,
        "SEND": _2801_SEND,
        "CONTAINER_OFFSET": _2801_CONTAINER,
        "REGISTRY_OFFSET": _2801_REGISTRY,
        "POSITION_OFFSET": _2801_POSITION,
        "CONNECTION_OFFSET": _2801_CONNECTION,
        "PING_VARIANT": _2801_PING,
        "make_table": _make_table_2801,
        "LOCAL_ROWS": (
            (_SLASH_LOCAL_ROWS["summon"], b"summon", _2801_STUB),
            (_SLASH_LOCAL_ROWS["s"], b"s", _2801_STUB),
        ),
    },
    "2301": {
        "SOURCE_SHA256": _2301_SHA256,
        "STUB_ADDRESS": _2301_STUB,
        "STUB": _STUB_2301,
        "TABLE_ADDRESS": _2301_TABLE,
        "SPAWN": _2301_SPAWN,
        "SEND": _2301_SEND,
        "CONTAINER_OFFSET": _2301_CONTAINER,
        "REGISTRY_OFFSET": _2301_REGISTRY,
        "POSITION_OFFSET": _2301_POSITION,
        "CONNECTION_OFFSET": _2301_CONNECTION,
        "PING_VARIANT": _2301_PING,
        "LOCAL_ROWS": (
            (_SLASH_LOCAL_ROWS["summon"], b"summon", _2301_STUB),
            (_SLASH_LOCAL_ROWS["s"], b"s", _2301_STUB),
        ),
    },
    "2103": {
        "SOURCE_SHA256": _2103_SHA256,
        "STUB_ADDRESS": _2103_STUB,
        "STUB": _STUB_2103,
        "TABLE_ADDRESS": _2103_TABLE,
        "SPAWN": _2103_SPAWN,
        "SEND": _2103_SEND,
        "CONTAINER_OFFSET": _2103_CONTAINER,
        "REGISTRY_OFFSET": _2103_REGISTRY,
        "POSITION_OFFSET": _2103_POSITION,
        "CONNECTION_OFFSET": _2103_CONNECTION,
        "PING_VARIANT": _2103_PING,
        "LOCAL_ROWS": (
            (_SLASH_LOCAL_ROWS["summon"], b"summon", _2103_STUB),
            (_SLASH_LOCAL_ROWS["s"], b"s", _2103_STUB),
        ),
    },
    "2001": {
        "SOURCE_SHA256": _2001_SHA256,
        "STUB_ADDRESS": _2001_STUB,
        "STUB": _STUB_2001,
        "TABLE_ADDRESS": _2001_TABLE,
        "SPAWN": _2001_SPAWN,
        "SEND": _2001_SEND,
        "CONTAINER_OFFSET": _2001_CONTAINER,
        "REGISTRY_OFFSET": _2001_REGISTRY,
        "POSITION_OFFSET": _2001_POSITION,
        "CONNECTION_OFFSET": _2001_CONNECTION,
        "PING_VARIANT": _2001_PING,
        # Rows claimed in slash-prefix's 2001 local-command table.
        "LOCAL_ROWS": (
            (_SLASH_LOCAL_ROWS["summon"], b"summon", _2001_STUB),
            (_SLASH_LOCAL_ROWS["s"], b"s", _2001_STUB),
        ),
    },
}
