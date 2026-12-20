"""Make `/` the custom-command prefix on the 2026121602 client.

Hooks the connected chat-submit path at `0x14003FB58` (replacing the
overwritten `mov rdi, [rsp+0x680]` instruction before `tp-command`'s hook)
and rewrites input before the existing dot-command hooks run:

- `/<command>` rewrites the first byte to `.` and continues through the normal
  dot-command chain (.tp, .godmode/.god, .heal, .speed, .s, proxy commands).
- `//<command>` shifts one byte left so the stock slash dispatcher receives
  `/<command>`. `//pos1`, `//pos2`, `//set <block>` and `//undo [count]` are
  rewritten to `.pos1`, `.pos2`, `.set <block>` and `.undo [count]` for the
  local server's WorldEdit dot commands; `//replace`, `//copy` and `//paste`
  (any arguments/flags, case-insensitive) are rewritten to `.replace`,
  `.copy` and `.paste` at the slash-dispatch entry `0x1400416A9`.
  This WorldEdit routing is a LAUNCH MODE: `make_stub("local")` keeps it for
  our local emulator, while `make_stub("server")` leaves every `//` line
  completely untouched (no shift, no dot rewrite, inert WorldEdit router),
  so the stock client sends it verbatim to a server with its own WorldEdit
  (the official server). The launcher picks the mode from its preset.
- `/c` and `/s` (exactly, no arguments) switch the local game mode directly to
  creative/survival via the client's own mode-apply routine `0x14031E5D0`.
  `/s <mob ...>` still rewrites to `.s <mob ...>`.
- `/fly` toggles the client's flying state byte `client+0x1460B` when the
  creative/spectator fly capability `client+0x14DF5` is set, printing
  `Flying.` / `Landed.` notices (the stock /fly command is gone in 1602).
- `/clearchat` is left as `/clearchat` so the stock client handler clears chat.
  `/cc` and `/cls` call the stock slash dispatcher with `/clearchat` directly.
- `/gold <n>` parses a decimal amount, writes it to the client coins field
  `client+0x12F68`, and prints `Gold set.`.
- `/spawn` teleports to the client's stored spawn point (`client+0x1474C`,
  z at `+0x14754`); in the Hall (`client+0x8570 == 1`) the configured Hall
  spawn point is used instead.
- `/setspawn` and `/spawnpoint` copy the current position to the client spawn
  point (`client+0x1474C` and its respawn copy `client+0x14404`) and to the
  configured Hall spawn point, then continue as `.setspawn` / `.spawnpoint`
  so the local server persists it and prints the confirmation.
- `/summon <...>` is rewritten to `.s <...>` (so `.s item ...` still reaches
  the proxy's summon-item mirror).
- `/hub` arms a bounded pending Hall-spawn snap (`ARM_TICKS`) and becomes
  `.hub`; the proxy maps `.hub` to the normal Hall join (the local server also
  handles `.hub` directly), and the per-tick helper snaps the player to the
  Hall spawn once and clears the counter. On that snap tick it also restores
  the `/hub` facing (yaw +pi/2, pitch 0) exactly once; the look direction is
    never touched on later ticks. The counter drains on every Hall tick, so
  a stale arm cannot pin the player later. In OUR Hub (`/hub` or `.hub` while
  the helper's realm flag is 1) the command is swallowed with an
  `Already in the Hub.` notice: no join, no reload, no snap. The flag is 0
  outside the Hall, 1 in OUR Hub and 2 after `/hall`; the tick sets 0 outside
  the Hall, 1 on a Hall entry without a command (portal arrivals) and keeps 2
  for the real Hall.
- `/hall` marks the real Hall in that flag, arms the same bounded Hall-spawn
  snap and becomes `.hall` (the
  read-only real Hall join). The real Hall is the same realm kind as our Hub,
  so the same tick helper applies; the server sends no teleport of its own.

The main stub lives in the unused `.xdata` padding at `0x142B5E640`; the
`/spawn` and `/gold` helpers live in the unused `.idata` padding at
`0x142B6525C` and `0x142B65359`. The `/cc`/`/cls`/`/clearchat` helper,
the `/setspawn`/`/spawnpoint`/`/hub` dispatcher, the realm-aware `/spawn`
wrapper, the `/fly` handler, the per-tick pending `/hub` teleport, and the
mutable Hall spawn coordinates live in the mapped zero tail of `.reloc`
(`0x142B8EB00` and `0x142B8EC60`). The WorldEdit `//` helper lives in the
unused `.rsrc` padding at `0x142B75580`; the `//replace`/`//copy`/`//paste`
router lives in the mapped zero tail of `.reloc` at `0x142B8EB98` and hooks
the stock slash-dispatch entry `0x1400416A9`; the `.hub` trampoline sits at
`0x142B8EC27` in the same tail. Section virtual sizes are raised to
their raw sizes and code sections marked executable; `--copy` builds extend
the `.reloc` section over its mapped zero tail via `pbmod.make_copy_loadable`.
The Hall spawn default is loaded from `_re/state/hall/spawn.json` when
available (built-in default `70.7053, 65.0, 64.4698`). Exact 2026121602 build
only (SHA-256 ddda...23bd).
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
ROUTING_LOCAL = "local"                       # our emulator: // -> dot commands
ROUTING_SERVER = "server"                      # any other server: leave // verbatim
ROUTINGS = (ROUTING_LOCAL, ROUTING_SERVER)
STUB_DOUBLE_SLASH_OFFSET = 0x2C                # shift block in the main stub
STUB_DOUBLE_SLASH_SIZE = 0x1A
IMAGE_BASE = 0x140000000
HOOK = 0x14003FB58
ORIGINAL = bytes.fromhex("488bbc2480060000")   # mov rdi, [rsp+0x680]
XDATA_SECTION = b".xdata"
IDATA_SECTION = b".idata"
RSRC_SECTION = b".rsrc"
STUB_ADDRESS = 0x142B5E640                     # .xdata VA + old virtual size
SPAWN_STUB_ADDRESS = 0x142B6525C               # .idata VA + old virtual size
GOLD_STUB_ADDRESS = 0x142B65359
CLEAR_STUB_ADDRESS = 0x142B8EB00               # .reloc mapped zero tail + 0x300
WE_STUB_ADDRESS = 0x142B75580                  # .rsrc VA + old virtual size
HELPER_ADDRESS = 0x142B8EC60                   # .reloc mapped zero tail + 0x460
HELPER_SIZE = 0x3A0
REPLACE_HOOK = 0x1400416A9                     # mov rcx, [rsp+0x70] before the slash dispatcher
REPLACE_ORIGINAL = bytes.fromhex("488b4c2470")  # mov rcx, [rsp+0x70]
REPLACE_RESUME = 0x1400416AE
CHAT_PATH = 0x14003FB7C
REPLACE_STUB_ADDRESS = 0x142B8EB98             # .reloc mapped zero tail gap before the helper
TRAMPOLINE_ADDRESS = 0x142B8EC27               # .reloc mapped zero tail gap after the router
HALL_SPAWN_OFFSET = 0x300
PENDING_OFFSET = 0x310
HUB_FLAG_OFFSET = PENDING_OFFSET + 2           # 0 outside the Hall, 1 OUR Hub, 2 the real Hall
ARM_OFFSET = 0x9E + 4                          # mov word [r11], ARM_TICKS in the /hub stub
HALL_MARK_OFFSET = 0x354                       # /hall: mark the real Hall, then arm
HUB_GUARD_OFFSET = 0x365                       # /hub: swallow when already in OUR Hub
DISPATCH_OFFSET = 0x12                         # jmp fallthrough at the helper entry
HALL_CHECK_OFFSET = 0x113                      # free gap before the /fly handler
ARM_TICKS = 0x258                             # bounded snap window (ticks in the Hall)
TICK_HOOK = 0x1402D92B9
TICK_ORIGINAL = bytes.fromhex("488d8c2490020000")  # lea rcx, [rsp+0x290]
TICK_RESUME = 0x1402D92C1
TICK_ADDRESS = HELPER_ADDRESS + 0x220
TICK_OFFSET = 0x220
CLEARCHAT_STR = 0x1425119E8
CONTINUE = 0x14003FB60
EPILOGUE = 0x140046DB7
PRINTER = 0x1402C37B0
MODE_APPLY = 0x14031E5D0
DISPATCHER = 0x14006CF30
FLY_ADDRESS = HELPER_ADDRESS + 0x140
SPAWN_WRAPPER_ADDRESS = HELPER_ADDRESS + 0x1C0
DEFAULT_HALL_SPAWN = (70.7053, 65.0, 64.4698)
# The native Hall spawn faces -pi/2; /hub deliberately turns the player
# around to +pi/2 (the value the old every-tick helper wrote, which the user
# knows as the /hub rotation fix).
HALL_SPAWN_YAW = 1.5707964
HALL_SPAWN_PITCH = 0.0
HALL_SPAWN_PATH = (Path(__file__).resolve().parents[3] / "_re" / "state"
                   / "hall" / "spawn.json")

STUB = bytes.fromhex(
    "488bbc24800600004885ff0f847b01000041803f2f0f85cc0503004883ff020f826301000041807f012f751a56488d57ff48"
    "89d1498d77014c89fff3a44889d75ee9fa6e01004883ff02753c410fb7070d20200000663d2f63740b663d2f73740ce93001"
    "0000ba01000000eb0231d2488b4c2470c68151b50000004531c0e80dff7bfde9ef864efd4883ff047513418b070d20202020"
    "3d2f666c790f84bf0603004883ff077239418b070d202020203d2f676f6c752a410fb6470483c8203c64751e418a47053c20"
    "74043c097512410fb6470683e83083f8097705e9396c00004883ff06723d418b070d202020203d2f737061752e410fb74704"
    "0d20200000663d776e751e4883ff060f84d1060300418a47063c200f84c50603003c090f84bd0603004883ff07726d418b07"
    "0d202020203d2f73756d755e410fb747040d20200000663d6d6f754e410fb6470683c8203c6e75424883ff07740c418a4707"
    "3c2074043c09753041c6072e41c647017356488d4ff9488d57fb498d7707498d7f02f3a44889d75eeb0441c6072e488b4424"
    "70e98a134efde985040300"
)
SPAWN_STUB = bytes.fromhex(
    "4c8b442470f2410f10804c470100f3410f108854470100410f138050450100f3410f118858450100410f13805c450100f341"
    "0f1188644501000f57d2410f111049c780684501000000000041c780704501000000000041c7809c4501000000000049c740"
    "600000000049c740780000000057498db88000000031c0b969000000f348ab5f49c780f03b010000000000410f1190684301"
    "00410f119078430100410f11908843010049c780984301000000000041c78048450100ffffffff49c780f845010000000000"
    "41c78000460100000000004c89c1488d151300000090909041b80d000000e869e475fde96b1a4efdc2a7615265737061776e"
    "65642e"
)
GOLD_STUB = bytes.fromhex(
    "4c8b44247031c04d8d4f064889fa4883ea064885d2741c450fb6114183ea304183fa09770e6bc00a4401d049ffc148ffca75"
    "e4418980682f01004c89c1488d151400000090909041b80c000000e805e475fde9071a4efd00c2a761476f6c64207365742e"
)
CLEAR_STUB = bytes.fromhex(
    "4883ff0a752f418b070d202020203d2f636c657520418b47040d202020203d617263687510410fb747080d20200000663d61"
    "74743a4883ff03751b410fb7070d20200000663d2f63750c410fb6470283c8203c6374234883ff04750f418b070d20202020"
    "3d2f636c73740e41c6072e488b442470e9e70f4bfd488b4c2470488d15632e98ff90909041b80a000000e89de34dfde91f82"
    "4bfd"
)
# Diverts a bare `.hub` to the /hub guard: the main stub exits early for text
# that does not start with `/`, so the dot form needs its own entry.
TRAMPOLINE = bytes.fromhex(
    "41803f2e751a4883ff047514418b070d202020203d2e6875627505e97e030000488b442470e90f0f4bfd"
)
WE_STUB = bytes.fromhex(
    "4883ff04726f418b070d202020203d2f73657475144883ff047456418a47043c20744e3c09744aeb4c4883ff0572463d2f"
    "756e64741d4883ff0575393d2f706f737532418a47040c203c3174243c327524eb1e418a47040c203c6f75184883ff0574"
    "0e418a47053c2074063c097402eb0441c6072e488b442470e961a54cfd"
)
HELPER_TEMPLATE = bytes.fromhex(
    "4883ff0974114883ff0b743c4883ff047473e989feffff418b070d202020203d2f7365740f8588000000418b47040d20"
    "2020203d737061777578410fb6470883c8203c6e756ceb6f418b070d202020203d2f737061755b418b47040d20202020"
    "3d776e706f754b410fb747080d20200000663d696e753b410fb6470a83c8203c74752feb32418b070d212020203d2f68"
    "7562751ee9cc02000090909090906641c703580241c6072e488b442470e94e0e4bfde9e9fdffff4c8b442470f2410f10"
    "8050450100f3410f108858450100410f13804c470100f3410f118854470100410f138004440100f3410f11880c440100"
    "4c8d1d09020000909090f2410f1103f3410f114b0841c6072e488b442470e9ed0d4bfd00000000000000000000000000"
    "00000000000000000000000000000000000000000000000000000000000000004c8b4424704180b8f54d010000743641"
    "80b00b4601000141f6800b460100017412488d15b801000090909041b80a000000eb22488d15b601000090909041b80a"
    "000000eb10488d155c01000090909041b816000000488b4c2470e8b14973fde9b37f4bfd000000000000000000000000"
    "000000000000000000000000000000004c8b4424704183b870850000010f852964fdff4c8d1d26010000909090f2410f"
    "1003f3410f104b08410f13804c470100f3410f118854470100410f138004440100f3410f11880c440100e9ed63fdff00"
    "00000000000000000000000000000000488d8c24900200009c5041534c8d1ddd00000083be70850000010f8584000000"
    "41807b0200750541c64302016641833b0074766641ff0b4c8d1da2000000488b8650450100493b03750c8b8658450100"
    "413b430874534c8d1d930000006641c70300004c8d1d76000000410f10030f1186504501000f11865c4501000f57c00f"
    "118668450100f30f118670450100c78674450100db0fc93fc7867845010000000000eb0541c6430200415b589de98fa3"
    "74fdc2a761416c726561647920696e20746865204875622ec2a763596f752063616e277420666c7920686572652e0000"
    "277420666c7920686572652e0000000000000000000000000000000000000000c2a761466c79696e672e000000000000"
    "c2a7374c616e6465642e00000000000000000000000000000000000000000000000000004c8d1db5ffffff41c6430202"
    "e939fdffff4c8d1da4ffffff488b4c247083b97085000001751c41807b02017515488d154affffff6a164158e8bf4773"
    "fde9c17d4bfd41c6430201e9fefcffff"
)


def _jmp(at, target, size=5):
    jump = b"\xe9" + struct.pack("<i", target - (at + 5))
    if len(jump) < size:
        jump += b"\x90" * (size - len(jump))
    return jump


def load_hall_spawn():
    """Read the persisted Hall spawn point, falling back to the baked default."""
    try:
        with open(HALL_SPAWN_PATH, encoding="utf-8") as f:
            data = json.load(f)
        position = data.get("position") if isinstance(data, dict) else None
        if isinstance(position, list) and len(position) == 3:
            values = tuple(float(v) for v in position)
            if all(math.isfinite(v) for v in values):
                return values
    except (OSError, ValueError, TypeError):
        pass
    return DEFAULT_HALL_SPAWN


def make_helper(spawn=DEFAULT_HALL_SPAWN):
    values = tuple(float(v) for v in spawn)
    if len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise ValueError("invalid Hall spawn point")
    helper = bytearray(HELPER_TEMPLATE)
    struct.pack_into("<3f", helper, HALL_SPAWN_OFFSET, *values)
    hall_check = make_hall_check()
    helper[HALL_CHECK_OFFSET:HALL_CHECK_OFFSET + len(hall_check)] = hall_check
    # Five-byte commands now go through the /hall token check instead of
    # dropping straight to the clear stub.
    struct.pack_into("<i", helper, DISPATCH_OFFSET + 1,
                     HELPER_ADDRESS + HALL_CHECK_OFFSET
                     - (HELPER_ADDRESS + DISPATCH_OFFSET + 5))
    return bytes(helper)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_hall_check():
    """`/hall` arm: match the token, then reuse the `/hub` snap arm.

    Reached from the helper dispatcher for five-byte commands. A miss falls
    back to the clear stub (which still rewrites a single `/` to `.`), so
    `/hallx` and friends keep their old behaviour.
    """
    at = HELPER_ADDRESS + HALL_CHECK_OFFSET
    code = bytes.fromhex("4883ff05")              # cmp rdi, 5
    misses = [len(code)]
    code += b"\x75\x00"                            # jne clear
    code += bytes.fromhex("418b07")                # mov eax, [r15]
    code += bytes.fromhex("0d20202020")            # or eax, 0x20202020
    code += bytes.fromhex("3d2f68616c")            # cmp eax, '/hal'
    misses.append(len(code))
    code += b"\x75\x00"                            # jne clear
    code += bytes.fromhex("418a4704")              # mov al, [r15+4]
    code += bytes.fromhex("0c20")                  # or al, 0x20
    code += bytes.fromhex("3c6c")                  # cmp al, 'l'
    misses.append(len(code))
    code += b"\x75\x00"                            # jne clear
    code += relative(b"\xe9", at + len(code),
                     HELPER_ADDRESS + HALL_MARK_OFFSET)
    clear = len(code)
    code += relative(b"\xe9", at + len(code), CLEAR_STUB_ADDRESS)
    code = bytearray(code)
    for field in misses:
        code[field + 1] = (clear - (field + 2)) & 0xFF
    return bytes(code)


def make_stub(routing=ROUTING_LOCAL):
    """Main chat-path stub; `routing` selects the `//` WorldEdit behaviour.

    In server mode the double-slash shift block is replaced by a jump back to
    the stock continuation with the text and length untouched, so `//pos1`
    reaches the server exactly as typed.
    """
    if routing == ROUTING_LOCAL:
        return STUB
    if routing != ROUTING_SERVER:
        raise ValueError(f"unknown WorldEdit routing: {routing!r}")
    code = bytearray(STUB)
    at = STUB_ADDRESS + STUB_DOUBLE_SLASH_OFFSET
    replacement = bytes.fromhex("488b442470")   # mov rax, [rsp+0x70]
    replacement += relative(b"\xe9", at + len(replacement), CONTINUE)
    replacement += b"\x90" * (STUB_DOUBLE_SLASH_SIZE - len(replacement))
    end = STUB_DOUBLE_SLASH_OFFSET + STUB_DOUBLE_SLASH_SIZE
    code[STUB_DOUBLE_SLASH_OFFSET:end] = replacement
    return bytes(code)


def make_spawn_stub():
    return SPAWN_STUB


def make_gold_stub():
    return GOLD_STUB


def make_clear_stub():
    return CLEAR_STUB


def make_we_stub():
    return WE_STUB


def make_replace_stub(routing=ROUTING_LOCAL):
    """Route `/replace`, `/copy` and `/paste` (shifted from `//...`) to the dot path.

    Runs at the stock slash-dispatch entry, where a leading `/` can only come
    from `//` (single-slash text was already rewritten to `.`). The token is
    matched case-insensitively and must be followed by end-of-string, a space
    or a tab; every other command re-executes the displaced load and resumes
    the stock handler. In server mode the hook is inert: it replays the load
    and resumes, leaving `//...` entirely to the server.
    """
    at = REPLACE_STUB_ADDRESS
    if routing == ROUTING_SERVER:
        code = bytes.fromhex("488b4c2470")         # mov rcx, [rsp+0x70]
        return code + relative(b"\xe9", at + len(code), REPLACE_RESUME)
    if routing != ROUTING_LOCAL:
        raise ValueError(f"unknown WorldEdit routing: {routing!r}")
    code = bytearray(bytes.fromhex("488b4c2470"))  # mov rcx, [rsp+0x70]
    fixups = []                                   # (displacement offset, label)
    labels = {}

    def emit(data):
        code.extend(bytes.fromhex(data))

    def jump(opcode, target):
        fixups.append((len(code) + 1, target))
        code.extend(opcode + b"\x00")

    def label(name):
        labels[name] = len(code)

    emit("4883ff05")                              # cmp rdi, 5
    jump(b"\x72", "miss")                          # jb miss
    emit("418b07")                                # mov eax, [r15]
    emit("0d20202020")                            # or eax, 0x20202020
    emit("3d2f636f70")                            # cmp eax, '/cop'
    jump(b"\x74", "copy")                          # je copy
    emit("3d2f706173")                            # cmp eax, '/pas'
    jump(b"\x74", "paste")                         # je paste
    emit("3d2f726570")                            # cmp eax, '/rep'
    jump(b"\x74", "replace")                       # je replace
    jump(b"\xeb", "miss")                          # jmp miss
    label("copy")
    emit("410fb64704")                            # movzx eax, byte [r15+4]
    emit("0c20")                                  # or al, 0x20
    emit("3c79")                                  # cmp al, 'y'
    jump(b"\x75", "miss")                          # jne miss
    emit("31c0b005")                                  # mov al, 5
    jump(b"\xeb", "boundary")                      # jmp boundary
    label("paste")
    emit("4883ff06")                              # cmp rdi, 6
    jump(b"\x72", "miss")                          # jb miss
    emit("410fb74704")                            # movzx eax, word [r15+4]
    emit("660d2020")                              # or ax, 0x2020
    emit("663d7465")                              # cmp ax, 'te'
    jump(b"\x75", "miss")                          # jne miss
    emit("31c0b006")                                  # mov al, 6
    jump(b"\xeb", "boundary")                      # jmp boundary
    label("replace")
    emit("4883ff08")                              # cmp rdi, 8
    jump(b"\x72", "miss")                          # jb miss
    emit("418b4704")                              # mov eax, [r15+4]
    emit("0d20202020")                            # or eax, 0x20202020
    emit("3d6c616365")                            # cmp eax, 'lace'
    jump(b"\x75", "miss")                          # jne miss
    emit("31c0b008")                                  # mov al, 8
    label("boundary")
    emit("410fb60407")                            # movzx eax, byte [r15+rax]
    emit("84c0")                                  # test al, al
    jump(b"\x74", "hit")                           # je hit
    emit("3c20")                                  # cmp al, ' '
    jump(b"\x74", "hit")                           # je hit
    emit("3c09")                                  # cmp al, 9
    jump(b"\x75", "miss")                          # jne miss
    label("hit")
    emit("41c6072e")                              # mov byte [r15], '.'
    fixups.append((len(code) + 1, "chat"))
    code.extend(b"\xe9\x00\x00\x00\x00")           # jmp CHAT_PATH
    label("miss")
    fixups.append((len(code) + 1, "resume"))
    code.extend(b"\xe9\x00\x00\x00\x00")           # jmp REPLACE_RESUME
    absolute = {"chat": CHAT_PATH, "resume": REPLACE_RESUME}
    for field, target in fixups:
        if target in absolute:
            code[field:field + 4] = struct.pack("<i", absolute[target] - (at + field + 4))
        else:
            code[field] = (labels[target] - (field + 1)) & 0xFF
    return bytes(code)


def make_replace_jump(address=REPLACE_STUB_ADDRESS):
    return relative(b"\xe9", REPLACE_HOOK, address)


def make_tick_jump(address=HELPER_ADDRESS):
    return _jmp(TICK_HOOK, address + TICK_OFFSET, len(TICK_ORIGINAL))


def make_hook_jump(address=STUB_ADDRESS):
    jump = relative(b"\xe9", HOOK, address)
    return jump + b"\x90" * (len(ORIGINAL) - len(jump))


def _section(pe, name):
    section = next((s for s in pe.sections
                    if s.Name.rstrip(b"\0") == name), None)
    if section is None:
        raise ValueError(f"{name.decode()} section not found")
    return section


def _tail_offset(pe, va):
    reloc = _section(pe, b".reloc")
    return reloc.PointerToRawData + (va - IMAGE_BASE - reloc.VirtualAddress)


def patch_image(source, routing=ROUTING_LOCAL):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    xdata = _section(pe, XDATA_SECTION)
    idata = _section(pe, IDATA_SECTION)
    rsrc = _section(pe, RSRC_SECTION)
    xcave = xdata.PointerToRawData + xdata.Misc_VirtualSize
    icave = idata.PointerToRawData + idata.Misc_VirtualSize
    rcave = rsrc.PointerToRawData + rsrc.Misc_VirtualSize
    xspare = xdata.SizeOfRawData - xdata.Misc_VirtualSize
    ispare = idata.SizeOfRawData - idata.Misc_VirtualSize
    rspare = rsrc.SizeOfRawData - rsrc.Misc_VirtualSize
    helper = make_helper(load_hall_spawn())
    stub = make_stub(routing)
    replace = make_replace_stub(routing)
    if IMAGE_BASE + xdata.VirtualAddress + xdata.Misc_VirtualSize != STUB_ADDRESS:
        raise ValueError("unexpected .xdata padding address")
    if IMAGE_BASE + idata.VirtualAddress + idata.Misc_VirtualSize != SPAWN_STUB_ADDRESS:
        raise ValueError("unexpected .idata padding address")
    if IMAGE_BASE + rsrc.VirtualAddress + rsrc.Misc_VirtualSize != WE_STUB_ADDRESS:
        raise ValueError("unexpected .rsrc padding address")
    if len(stub) > xspare or source[xcave:xcave + xspare] != bytes(xspare):
        raise ValueError("expected empty .xdata padding is unavailable")
    if (len(SPAWN_STUB) + len(GOLD_STUB) > ispare
            or source[icave:icave + ispare] != bytes(ispare)):
        raise ValueError("expected empty .idata padding is unavailable")
    if len(WE_STUB) > rspare or source[rcave:rcave + rspare] != bytes(rspare):
        raise ValueError("expected empty .rsrc padding is unavailable")
    if GOLD_STUB_ADDRESS != SPAWN_STUB_ADDRESS + len(SPAWN_STUB):
        raise ValueError("unexpected gold stub address")
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    tick = pe.get_offset_from_rva(TICK_HOOK - IMAGE_BASE)
    replace_hook = pe.get_offset_from_rva(REPLACE_HOOK - IMAGE_BASE)
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original hook instructions")
    if source[tick:tick + len(TICK_ORIGINAL)] != TICK_ORIGINAL:
        raise ValueError("unexpected original tick hook instructions")
    if source[replace_hook:replace_hook + len(REPLACE_ORIGINAL)] != REPLACE_ORIGINAL:
        raise ValueError("unexpected original replace hook instructions")
    result = bytearray(source)
    result[xcave:xcave + len(stub)] = stub
    result[icave:icave + len(SPAWN_STUB)] = SPAWN_STUB
    gold_at = icave + len(SPAWN_STUB)
    result[gold_at:gold_at + len(GOLD_STUB)] = GOLD_STUB
    result[rcave:rcave + len(WE_STUB)] = WE_STUB
    clear_at = _tail_offset(pe, CLEAR_STUB_ADDRESS)
    helper_at = _tail_offset(pe, HELPER_ADDRESS)
    replace_at = _tail_offset(pe, REPLACE_STUB_ADDRESS)
    # The router grows into the free .reloc tail between the clear stub and the
    # helper; it must never overlap either neighbour.
    if CLEAR_STUB_ADDRESS + len(CLEAR_STUB) > REPLACE_STUB_ADDRESS:
        raise ValueError("clear stub overlaps the WorldEdit router")
    if len(replace) > TRAMPOLINE_ADDRESS - REPLACE_STUB_ADDRESS:
        raise ValueError("WorldEdit router overlaps the hub trampoline")
    if len(TRAMPOLINE) > HELPER_ADDRESS - TRAMPOLINE_ADDRESS:
        raise ValueError("hub trampoline does not fit the .reloc tail")
    tail_end = helper_at + len(helper)
    if len(result) < tail_end:
        result.extend(bytes(tail_end - len(result)))
    result[clear_at:clear_at + len(CLEAR_STUB)] = CLEAR_STUB
    result[helper_at:helper_at + len(helper)] = helper
    result[replace_at:replace_at + len(replace)] = replace
    trampoline_at = _tail_offset(pe, TRAMPOLINE_ADDRESS)
    result[trampoline_at:trampoline_at + len(TRAMPOLINE)] = TRAMPOLINE
    for section in (xdata, idata, rsrc):
        header = section.get_file_offset()
        struct.pack_into("<I", result, header + 8, section.SizeOfRawData)
        chars = struct.unpack_from("<I", result, header + 0x24)[0]
        struct.pack_into("<I", result, header + 0x24, chars | 0x20000000)
    result[hook:hook + len(ORIGINAL)] = make_hook_jump()
    result[tick:tick + len(TICK_ORIGINAL)] = make_tick_jump(HELPER_ADDRESS)
    result[replace_hook:replace_hook + len(REPLACE_ORIGINAL)] = make_replace_jump()
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="unmodified 2026121602 Pebble.exe")
    parser.add_argument("output", type=Path, help="new output file; must not already exist")
    parser.add_argument("--worldedit-routing", choices=ROUTINGS, default=ROUTING_LOCAL,
                        help="local: route // WorldEdit to dot commands (our emulator); "
                             "server: leave // lines untouched for the server's WorldEdit")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("source and output must be different files")
    try:
        modified = patch_image(args.source.read_bytes(), args.worldedit_routing)
        if len(modified) > args.source.stat().st_size:
            from . import pbmod
            modified = pbmod.make_copy_loadable(modified)
        with args.output.open("xb") as out:
            out.write(modified)
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        parser.exit(1, f"Not patched: {exc}\n")
    print(f"Created {args.output}; no existing executable was replaced.")


if __name__ == "__main__":
    main()
