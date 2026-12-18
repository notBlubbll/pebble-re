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


def make_table():
    table = bytearray()
    for kind, name in NAMES:
        raw = name.encode("ascii")
        table += bytes((len(raw), kind)) + raw
    for kind, name in CRITTER_NAMES:
        raw = name.encode("ascii")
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
