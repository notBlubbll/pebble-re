"""Player-name form of `.tp` / `/tp` for the 2026121602 client (tp-command 0.3.0).

The chat hook `0x14003FB60` (owned by `tp_bridge_1207`) is retargeted to this
stub, which matches `.tp <name>` / `/tp <name>` (exactly one token) and falls
back to the untouched coordinate stub at `0x142B8E800` for everything else
(three-token coordinates keep their exact old bytes and behaviour).

Name resolution is the same rule `.tpa` uses: exact name or unique prefix,
case-insensitive, over the online roster `client+0xAC00` (records of 0x50
bytes, name pointer at `+0x40`, length at `+0x48`).  The target's current pose
is read from the client's remote-player render entry (pointer at
`client+0x1180`); the entry's id string is checked against the roster id
before anything is written, and the snap uses the shared
`position_snap_1207` writer (the same one `/back` uses).  The entry's id is
checked against the roster id, so a player who is not in this world (or a
realm with several remote players, where the single entry cannot be
attributed) is refused with `<name> is not in this world.` rather than
teleporting to the wrong player.  Replies use the canonical roster name.

The stub lives in the zero `.rdata` run at `0x1428ACB33` (the neighbouring run
`0x1428ACE38` belongs to the server-owned `hub_potlings` mod; this stub stays
below it).
Exact 2026121602 build only (SHA-256 ddda...23bd).
"""
import struct

from . import position_snap_1207 as position_snap
from .back_command_1207 import Builder

IMAGE_BASE = 0x140000000
SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"

HOOK = 0x14003FB60
OLD_STUB = 0x142B8E800
PRINTER = 0x1402C37B0
EPILOGUE = 0x140046DB7
PLAYER_STUB_ADDRESS = 0x1428ACB33
PLAYER_STUB_LIMIT = 0x303          # hub_potlings owns the run at 0x1428ACE38
PLAYER_DATA_ADDRESS = 0x1427B5650  # code and its read-only data live in separate zero runs
PLAYER_DATA_LIMIT = 0x248

ROSTER_PTR = 0xAC00
ROSTER_COUNT = 0xAC08
ROSTER_STRIDE = 0x50
ROSTER_NAME = 0x40
ROSTER_NAME_LEN = 0x48
ROSTER_ID = 0x20                  # id String inside a roster record
ROSTER_ID_PTR = 0x28

MSG_TELEPORTED = b"\xc2\xa7aTeleported to "
MSG_NOT_HERE = b" is not in this world."
MSG_NO_PLAYER = b"\xc2\xa7cNo player named "
SUFFIX = b"."


def make_player_stub(address=PLAYER_STUB_ADDRESS):
    if address != PLAYER_STUB_ADDRESS:
        raise ValueError("tp player stub is assembled for the fixed .rdata address")
    b = Builder(address)
    # r15 = text, rdi = length, [rsp+0x70] = client.
    b.emit("53")                      # push rbx
    b.emit("55")                      # push rbp
    b.emit("4154")                    # push r12
    b.emit("4155")                    # push r13
    # ".tp <one token>" only; everything else falls through to the old stub.
    b.emit("4883ff05")                # cmp rdi, 5
    b.jcc("82", "fall")                # jb fall
    b.emit("4d89fa")                  # mov r10, r15
    b.emit("4989fb")                  # mov r11, rdi
    b.emit("418b02")                  # mov eax, [r10]
    b.emit("0d20202020")              # or eax, 0x20202020
    b.emit("3d2e747020")              # cmp eax, '.tp '
    b.jcc("84", "prefix")             # je prefix
    b.emit("3d2f747020")              # cmp eax, '/tp '
    b.jcc("85", "fall")               # jne fall
    b.label("prefix")
    b.emit("4983c204")                # add r10, 4
    b.emit("4983eb04")                # sub r11, 4
    b.label("skip1")
    b.emit("4d85db")                  # test r11, r11
    b.jcc("84", "fall")               # jz fall
    b.emit("418a02")                  # mov al, [r10]
    b.emit("3c20")                    # cmp al, ' '
    b.jcc("84", "adv1")               # je adv1
    b.emit("3c09")                    # cmp al, 9
    b.jcc("85", "token")              # jne token
    b.label("adv1")
    b.emit("49ffc2")                  # inc r10
    b.emit("49ffcb")                  # dec r11
    b.jmp("skip1")
    b.label("token")
    b.emit("4d89d4")                  # mov r12, r10
    b.emit("4531ed")                  # xor r13d, r13d
    b.label("scan")
    b.emit("4d85db")                  # test r11, r11
    b.jcc("84", "end_token")           # jz end_token
    b.emit("418a02")                  # mov al, [r10]
    b.emit("3c20")                    # cmp al, ' '
    b.jcc("84", "end_token")           # je end_token
    b.emit("3c09")                    # cmp al, 9
    b.jcc("84", "end_token")           # je end_token
    b.emit("49ffc2")                  # inc r10
    b.emit("49ffc5")                  # inc r13
    b.emit("49ffcb")                  # dec r11
    b.jmp("scan")
    b.label("end_token")
    b.label("skip2")
    b.emit("4d85db")                  # test r11, r11
    b.jcc("84", "one_token")           # jz one_token
    b.emit("418a02")                  # mov al, [r10]
    b.emit("3c20")                    # cmp al, ' '
    b.jcc("84", "adv2")               # je adv2
    b.emit("3c09")                    # cmp al, 9
    b.jcc("85", "fall")               # jne fall
    b.label("adv2")
    b.emit("49ffc2")                  # inc r10
    b.emit("49ffcb")                  # dec r11
    b.jmp("skip2")
    b.label("one_token")
    b.emit("4c8b8424 90000000".replace(" ", ""))  # mov r8, [rsp+0x90] client
    b.emit("4d89c3")                  # mov r11, r8
    # search the online roster for a unique name / prefix match
    b.emit("498b98" + struct.pack("<I", ROSTER_PTR).hex())    # mov rbx, [r8+0xac00]
    b.emit("498ba8" + struct.pack("<I", ROSTER_COUNT).hex())  # mov rbp, [r8+0xac08]
    b.emit("4531c9")                  # xor r9d, r9d   match count
    b.emit("4531d2")                  # xor r10d, r10d matched record
    b.emit("4885ed")                  # test rbp, rbp
    b.jcc("84", "no_player")           # jz no_player
    b.label("roster_loop")
    b.emit("488b53" + format(ROSTER_NAME_LEN, "02x"))   # mov rdx, [rbx+0x48]
    b.emit("4c39ea")                  # cmp rdx, r13
    b.jcc("82", "next")               # jb next
    b.emit("488b73" + format(ROSTER_NAME, "02x"))       # mov rsi, [rbx+0x40]
    b.emit("4c89e7")                  # mov rdi, r12
    b.emit("4c89e9")                  # mov rcx, r13
    b.label("name_cmp")
    b.emit("8a06")                    # mov al, [rsi]
    b.emit("8a17")                    # mov dl, [rdi]
    b.emit("0c20")                    # or al, 0x20
    b.emit("80ca20")                  # or dl, 0x20
    b.emit("38d0")                    # cmp al, dl
    b.jcc("85", "next")               # jne next
    b.emit("48ffc6")                  # inc rsi
    b.emit("48ffc7")                  # inc rdi
    b.emit("48ffc9")                  # dec rcx
    b.jcc("85", "name_cmp")           # jnz name_cmp
    b.emit("41ffc1")                  # inc r9d
    b.emit("4989da")                  # mov r10, rbx
    b.label("next")
    b.emit("4883c350")                # add rbx, 0x50
    b.emit("48ffcd")                  # dec rbp
    b.jcc("85", "roster_loop")        # jnz roster_loop
    b.emit("4183f901")                # cmp r9d, 1
    b.jcc("85", "no_player")           # jne no_player
    _emit_pose_lookup(b)
    _emit_print(b, "msg_tp", len(MSG_TELEPORTED), "suffix", len(SUFFIX))
    b.jmp("done")
    b.label("no_player")
    _emit_print(b, "msg_none", len(MSG_NO_PLAYER), "suffix", len(SUFFIX))
    b.jmp("done")
    b.label("not_here")
    _emit_print(b, "", 0, "msg_here", len(MSG_NOT_HERE))
    b.jmp("done")
    b.label("fall")
    b.emit("415d")                    # pop r13
    b.emit("415c")                    # pop r12
    b.emit("5d")                      # pop rbp
    b.emit("5b")                      # pop rbx
    b.emit("488b8424 70000000".replace(" ", ""))  # mov rax, [rsp+0x70]
    b.emit("e9")
    b.code.extend(struct.pack("<i", OLD_STUB - (address + len(b.code) + 4)))
    b.label("done")
    b.emit("415d")                    # pop r13
    b.emit("415c")                    # pop r12
    b.emit("5d")                      # pop rbp
    b.emit("5b")                      # pop rbx
    b.emit("e9")
    b.code.extend(struct.pack("<i", EPILOGUE - (address + len(b.code) + 4)))

    data, data_offsets = make_data(len(b.code))
    absolute = {name: PLAYER_DATA_ADDRESS + offset for name, offset in data_offsets.items()}
    code = b.finish(absolute)
    return code, data


def _emit_pose_lookup(b):
    """Resolve the unique roster record in `r10` to its pose and snap to it.

    Reads the remote-player render entry (pointer at `client+0x1180`), checks
    its id string against the roster id and only then writes the pose.
    """
    # reply with the canonical roster name, not the typed spelling
    b.emit("4d8b62" + format(ROSTER_NAME, "02x"))       # mov r12, [r10+0x40]
    b.emit("4d8b6a" + format(ROSTER_NAME_LEN, "02x"))   # mov r13, [r10+0x48]
    b.emit("4d8b4a" + format(ROSTER_ID, "02x"))     # mov r9, [r10+0x20]  id length
    b.emit("498b5a" + format(ROSTER_ID_PTR, "02x"))  # mov rbx, [r10+0x28] id pointer
    b.emit("4d85c9")                  # test r9, r9
    b.jcc("84", "not_here")           # jz not_here
    b.emit("4983f940")                # cmp r9, 0x40
    b.jcc("87", "not_here")           # ja not_here
    b.emit("498b88" + struct.pack("<I", 0x1188).hex())   # mov rcx, [r8+0x1188]
    b.emit("4883f901")                # cmp rcx, 1
    b.jcc("85", "not_here")           # jne not_here
    b.emit("498bb0" + struct.pack("<I", 0x1180).hex())   # mov rsi, [r8+0x1180]
    b.emit("488b7e58")                # mov rdi, [rsi+0x58]
    b.emit("488b4e60")                # mov rcx, [rsi+0x60]
    b.emit("4c39c9")                  # cmp rcx, r9
    b.jcc("84", "have_id")            # je have_id
    b.emit("4c39cf")                  # cmp rdi, r9
    b.jcc("85", "not_here")           # jne not_here
    b.emit("4889cf")                  # mov rdi, rcx
    b.label("have_id")
    b.emit("4c89c9")                  # mov rcx, r9
    b.label("id_cmp")
    b.emit("8a07")                    # mov al, [rdi]
    b.emit("3a03")                    # cmp al, [rbx]
    b.jcc("85", "not_here")           # jne not_here
    b.emit("48ffc7")                  # inc rdi
    b.emit("48ffc3")                  # inc rbx
    b.emit("48ffc9")                  # dec rcx
    b.jcc("85", "id_cmp")             # jnz id_cmp
    b.emit("488d76f0")                # lea rsi, [rsi-0x10]
    b.code.extend(position_snap.make_snap_register())


def _emit_print(b, prefix_label, prefix_len, suffix_label, suffix_len):
    """Print prefix + name + suffix.

    Uses r12 = name pointer, r13 = name length, r11 = client pointer, and the
    64-byte scratch buffer in our data block.
    """
    b.emit("488d3d")                  # lea rdi, [rip+buf]
    b.fixups.append((len(b.code), 4, "buf", "rel"))
    b.code.extend(b"\x00" * 4)
    if prefix_len:
        b.emit("488d35")              # lea rsi, [rip+prefix]
        b.fixups.append((len(b.code), 4, prefix_label, "rel"))
        b.code.extend(b"\x00" * 4)
        b.emit("b9" + struct.pack("<I", prefix_len).hex())   # mov ecx, prefix_len
        b.emit("f3a4")                # rep movsb
    b.emit("4c89e6")                  # mov rsi, r12
    b.emit("4c89e9")                  # mov rcx, r13
    b.emit("f3a4")                    # rep movsb
    if suffix_len:
        b.emit("488d35")              # lea rsi, [rip+suffix]
        b.fixups.append((len(b.code), 4, suffix_label, "rel"))
        b.code.extend(b"\x00" * 4)
        b.emit("b9" + struct.pack("<I", suffix_len).hex())   # mov ecx, suffix_len
        b.emit("f3a4")                # rep movsb
    b.emit("4c89d9")                  # mov rcx, r11
    b.emit("488d15")                  # lea rdx, [rip+buf]
    b.fixups.append((len(b.code), 4, "buf", "rel"))
    b.code.extend(b"\x00" * 4)
    b.emit("41b8" + struct.pack("<I", prefix_len + suffix_len).hex())  # mov r8d, total
    b.emit("4501e8")                  # add r8d, r13d
    b.call(PRINTER)


def make_data(code_length):
    out = bytearray()
    offsets = {}

    def place(name, payload, align=8):
        while (PLAYER_DATA_ADDRESS + len(out)) % align:
            out.append(0)
        offsets[name] = len(out)
        out.extend(payload)

    place("buf", b"\x00" * 64, align=8)
    place("msg_tp", MSG_TELEPORTED)
    place("msg_none", MSG_NO_PLAYER)
    place("msg_here", MSG_NOT_HERE)
    place("suffix", SUFFIX)
    return bytes(out), offsets


def make_hook_jump(address=PLAYER_STUB_ADDRESS):
    return b"\xe9" + struct.pack("<i", address - (HOOK + 5))


# --------------------------------------------------------------------------- #
# build 2001: the chat chain was refactored (hook 0x1400793A2, rax = text,
# rdx = length, rbx = client).  The remote-player render entry the 1602 stub
# reads (client+0x1180/+0x1188, id at entry+0x58/+0x60, pose at entry-0x10) has
# no evidenced 2001 location (docs/builds/2001/remote-players.md).  The SERVER
# already knows every player's pose and realm, so `.tp <player>` is a server
# command on 2001: this stub recognizes the name form only to hand it back to
# the game dispatcher untouched (no local snap, no local reply).  The
# coordinate form still goes to the tp_bridge stub.
# --------------------------------------------------------------------------- #
from .slash_prefix_1207 import _Asm as _Asm2001  # noqa: E402

_TPP2001 = {
    "HOOK": 0x1400793A2,
    "PLAYER_STUB_ADDRESS": 0x142FBC800,       # free tail of the .rdata gradient run
    "PLAYER_STUB_LIMIT": 0x180,
    "PLAYER_DATA_ADDRESS": 0x14313F8D0,       # .rdata zero run
    "PLAYER_DATA_LIMIT": 0x130,
    "COORD_STUB": 0x1433F6800,
    "EPILOGUE": 0x140079808,
    "FALL": 0x1400793AB,                      # dispatcher continuation after the hook
    "PRINTER": 0x1403243D0,
    # Reserved: the 2001 stub never prints it, but the data patch keeps the
    # verified tp-command patch set (and its dry-run count) intact.
    "MSG": b"\xc2\xa7c.tp <player> is handled by the server.",
}


def _make_player_stub(address, h):
    """Hand `.tp <one name token>` back to the dispatcher; keep coordinates local.

    Since 2001 there is no reliable client-side pose store for other players,
    so the name form must reach the server like any unconsumed dot command.
    The stub only classifies the line: one non-coordinate token falls through
    to ``FALL`` (rax/rdx restored), everything else goes to the coordinate
    stub.
    """
    if address != h["PLAYER_STUB_ADDRESS"]:
        raise ValueError("tp player stub is assembled for the fixed .rdata address")
    a = _Asm2001(address)
    a.emit("50")                       # push rax (text)
    a.emit("52")                       # push rdx (length)
    a.emit("4883fa05")                 # cmp rdx, 5
    a.jcc("82", "coord")               # jb coord
    a.emit("4989c2")                   # mov r10, rax
    a.emit("4989d3")                   # mov r11, rdx
    a.emit("418b02")                   # mov eax, [r10]
    a.emit("0d20202020")               # or eax, 0x20202020
    a.emit("3d2e747020")               # cmp eax, '.tp '
    a.jcc("84", "prefix")              # je
    a.emit("3d2f747020")               # cmp eax, '/tp '
    a.jcc("85", "coord")               # jne coord
    a.label("prefix")
    a.emit("4983c204")                 # add r10, 4
    a.emit("4983eb04")                 # sub r11, 4
    a.emit("4531c9")                   # xor r9d, r9d
    a.label("loop")
    a.emit("4d85db")                   # test r11, r11
    a.jcc("84", "done")                # jz done
    a.emit("418a02")                   # mov al, [r10]
    a.emit("3c20")                     # cmp al, ' '
    a.jcc("84", "adv")                 # je
    a.emit("3c09")                     # cmp al, 9
    a.jcc("84", "adv")                 # je
    a.emit("41ffc1")                   # inc r9d
    a.emit("4183f902")                 # cmp r9d, 2
    a.jcc("83", "coord")               # jae coord (more than one token)
    a.label("tok")
    a.emit("4d85db")                   # test r11, r11
    a.jcc("84", "done")                # jz done
    a.emit("418a02")                   # mov al, [r10]
    a.emit("3c20")                     # cmp al, ' '
    a.jcc("84", "adv")                 # je
    a.emit("3c09")                     # cmp al, 9
    a.jcc("84", "adv")                 # je
    a.emit("49ffc2")                   # inc r10
    a.emit("49ffcb")                   # dec r11
    a.jmp("tok")
    a.label("adv")
    a.emit("49ffc2")                   # inc r10
    a.emit("49ffcb")                   # dec r11
    a.jmp("loop")
    a.label("done")
    a.emit("4183f901")                 # cmp r9d, 1
    a.jcc("85", "coord")               # jne coord
    # Exactly one name token: restore the dispatcher registers and let the
    # game forward the line to the server.  The player form is never consumed.
    a.emit("5a")                       # pop rdx
    a.emit("58")                       # pop rax
    a.jmp("fall_abs")
    a.label("coord")
    a.emit("5a")                       # pop rdx
    a.emit("58")                       # pop rax
    a.jmp("coord_abs")
    code = a.finish({"fall_abs": h["FALL"],
                     "coord_abs": h["COORD_STUB"]})
    return code, h["MSG"]


def _make_hook_jump(h):
    return (b"\xe9" + struct.pack("<i", h["PLAYER_STUB_ADDRESS"] - (h["HOOK"] + 5))
            + b"\x90" * 4)


def _make_player_stub_2001(address):
    return _make_player_stub(address, _TPP2001)


def _make_hook_jump_2001():
    return _make_hook_jump(_TPP2001)


# 2103: same chat-submit hook as tp_bridge (0x140078982); the name form is
# still forwarded to the server (the remote-pose entry has no 2103 evidence).
_TPP2103 = {
    "HOOK": 0x140078982,
    "PLAYER_STUB_ADDRESS": 0x143021780,       # rdata_tp_player_stub (caves.py)
    "PLAYER_STUB_LIMIT": 0x180,
    "PLAYER_DATA_ADDRESS": 0x1431A7890,       # rdata_tp_player_data
    "PLAYER_DATA_LIMIT": 0x130,
    "COORD_STUB": 0x143463A00,
    "EPILOGUE": 0x140078DE8,
    "FALL": 0x14007898B,
    "PRINTER": 0x14032BDB0,
    "MSG": b"\xc2\xa7c.tp <player> is handled by the server.",
}


def _make_player_stub_2103(address):
    return _make_player_stub(address, _TPP2103)


def _make_hook_jump_2103():
    return _make_hook_jump(_TPP2103)


# 2301: the chat hook moved to 0x140078F02 (+0x580), fall 0x140078F0B and
# epilogue 0x140079368; printer 0x14032B0A0; the stub/data caves are the
# rdata_tp_player_stub / rdata_tp_player_data families of the 2301 cave map.
_TPP2301 = {
    "HOOK": 0x140078F02,
    "PLAYER_STUB_ADDRESS": 0x1430077C0,       # rdata_tp_player_stub (caves.py)
    "PLAYER_STUB_LIMIT": 0x180,
    "PLAYER_DATA_ADDRESS": 0x14318C810,       # rdata_tp_player_data
    "PLAYER_DATA_LIMIT": 0x130,
    "COORD_STUB": 0x14344AC00,
    "EPILOGUE": 0x140079368,
    "FALL": 0x140078F0B,
    "PRINTER": 0x14032B0A0,
    "MSG": b"\xc2\xa7c.tp <player> is handled by the server.",
}


def _make_player_stub_2301(address):
    return _make_player_stub(address, _TPP2301)


def _make_hook_jump_2301():
    return _make_hook_jump(_TPP2301)


# 2801: the chat hook is at 0x14008A3A2 (chat-submit 0x14008A310 = 2301
# 0x140078E70 + 0x114A0), fall 0x14008A3AB, epilogue 0x14008A808, printer
# 0x1403C5F60.  Caves from caves.py: rdata_tp_player_stub 0x143895EC0 (0x180)
# and rdata_tp_player_data 0x143A18FD0, which is only 0x30 bytes on 2801 (the
# 2001+ classifier stores just its 0x29-byte MSG there).
_TPP2801 = {
    "HOOK": 0x14008A3A2,
    "PLAYER_STUB_ADDRESS": 0x143895EC0,       # rdata_tp_player_stub (caves.py)
    "PLAYER_STUB_LIMIT": 0x180,
    "PLAYER_DATA_ADDRESS": 0x143A18FD0,       # rdata_tp_player_data (caves.py, 0x30)
    "PLAYER_DATA_LIMIT": 0x30,
    "COORD_STUB": 0x143D3B800,
    "EPILOGUE": 0x14008A808,
    "FALL": 0x14008A3AB,
    "PRINTER": 0x1403C5F60,
    "MSG": b"\xc2\xa7c.tp <player> is handled by the server.",
}


def _make_player_stub_2801(address):
    return _make_player_stub(address, _TPP2801)


def _make_hook_jump_2801():
    return _make_hook_jump(_TPP2801)


BUILDS = {
    "2001": {
        "SOURCE_SHA256": "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816",
        "HOOK": _TPP2001["HOOK"],
        "PLAYER_STUB_ADDRESS": _TPP2001["PLAYER_STUB_ADDRESS"],
        "PLAYER_STUB_LIMIT": _TPP2001["PLAYER_STUB_LIMIT"],
        "PLAYER_DATA_ADDRESS": _TPP2001["PLAYER_DATA_ADDRESS"],
        "PLAYER_DATA_LIMIT": _TPP2001["PLAYER_DATA_LIMIT"],
        "make_player_stub": _make_player_stub_2001,
        "make_hook_jump": _make_hook_jump_2001,
    },
    "2103": {
        "SOURCE_SHA256": "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada",
        "HOOK": _TPP2103["HOOK"],
        "PLAYER_STUB_ADDRESS": _TPP2103["PLAYER_STUB_ADDRESS"],
        "PLAYER_STUB_LIMIT": _TPP2103["PLAYER_STUB_LIMIT"],
        "PLAYER_DATA_ADDRESS": _TPP2103["PLAYER_DATA_ADDRESS"],
        "PLAYER_DATA_LIMIT": _TPP2103["PLAYER_DATA_LIMIT"],
        "make_player_stub": _make_player_stub_2103,
        "make_hook_jump": _make_hook_jump_2103,
    },
    "2301": {
        "SOURCE_SHA256": "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9",
        "HOOK": _TPP2301["HOOK"],
        "PLAYER_STUB_ADDRESS": _TPP2301["PLAYER_STUB_ADDRESS"],
        "PLAYER_STUB_LIMIT": _TPP2301["PLAYER_STUB_LIMIT"],
        "PLAYER_DATA_ADDRESS": _TPP2301["PLAYER_DATA_ADDRESS"],
        "PLAYER_DATA_LIMIT": _TPP2301["PLAYER_DATA_LIMIT"],
        "make_player_stub": _make_player_stub_2301,
        "make_hook_jump": _make_hook_jump_2301,
    },
    "2801": {
        "SOURCE_SHA256": "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2",
        "HOOK": _TPP2801["HOOK"],
        "PLAYER_STUB_ADDRESS": _TPP2801["PLAYER_STUB_ADDRESS"],
        "PLAYER_STUB_LIMIT": _TPP2801["PLAYER_STUB_LIMIT"],
        "PLAYER_DATA_ADDRESS": _TPP2801["PLAYER_DATA_ADDRESS"],
        "PLAYER_DATA_LIMIT": _TPP2801["PLAYER_DATA_LIMIT"],
        "make_player_stub": _make_player_stub_2801,
        "make_hook_jump": _make_hook_jump_2801,
    },
}


def patch_image(source):
    """Apply the whole tp-command 0.3.0 mod: coordinate stub, player stub, hook."""
    import hashlib

    import pefile

    from . import tp_bridge_1207 as tp

    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    reloc = next((s for s in pe.sections if s.Name.rstrip(b"\0") == b".reloc"), None)
    if reloc is None:
        raise ValueError("reloc section not found")
    tail_va = IMAGE_BASE + reloc.VirtualAddress + reloc.SizeOfRawData
    if tail_va != tp.STUB_ADDRESS:
        raise ValueError("unexpected mapped tail address")
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if source[hook:hook + len(tp.ORIGINAL)] != tp.ORIGINAL:
        raise ValueError("unexpected original hook instructions")
    player_offset = pe.get_offset_from_rva(PLAYER_STUB_ADDRESS - IMAGE_BASE)
    if source[player_offset:player_offset + PLAYER_STUB_LIMIT] != bytes(PLAYER_STUB_LIMIT):
        raise ValueError("expected empty .rdata padding is unavailable")
    data_offset = pe.get_offset_from_rva(PLAYER_DATA_ADDRESS - IMAGE_BASE)
    if source[data_offset:data_offset + PLAYER_DATA_LIMIT] != bytes(PLAYER_DATA_LIMIT):
        raise ValueError("expected empty .rdata data padding is unavailable")
    code, data = make_player_stub(PLAYER_STUB_ADDRESS)
    if len(code) > PLAYER_STUB_LIMIT or len(data) > PLAYER_DATA_LIMIT:
        raise ValueError("tp player stub does not fit its reserved caves")
    tail_offset = reloc.PointerToRawData + reloc.SizeOfRawData
    result = bytearray(source)
    needed = tail_offset + len(tp.STUB)
    if len(result) < needed:
        result.extend(bytes(needed - len(result)))
    result[tail_offset:tail_offset + len(tp.STUB)] = tp.STUB
    result[player_offset:player_offset + len(code)] = code
    result[data_offset:data_offset + len(data)] = data
    result[hook:hook + len(tp.ORIGINAL)] = (
        make_hook_jump() + b"\x90" * (len(tp.ORIGINAL) - 5))
    return bytes(result)
