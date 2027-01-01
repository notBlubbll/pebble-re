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
  creative/survival via the client's own mode-apply routine `0x14031E5D0` on
  1602, 2001 and 2103.
  On 2301 and 2801, `/c` is instead rewritten to the server's `.c` toggle (the
  mode toggle that answers with `game_mode`): a local creative is one the
  server never learns about, so it did not last in a server world (2026-12-27).
  A fresh session starts in survival (the stock client's default), so the
  first `/c` enters creative and the next toggles back to survival.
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
  spawn point is used instead. On 2001, 2103 and 2301 it also restores the
  `/hub` facing (yaw +pi/2, pitch 0: `_spawn_facing`, 2026-12-30 - the user:
  "make /spawn actually rotate the same way as our /hub does"). The 1602
  hand-assembled stub keeps its length (its gold stub address is pinned in
  the cave map and the docs) and does not turn the player.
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
    a stale arm cannot pin the player later. The flag is 0
  outside the Hall, 1 in OUR Hub and 2 after `/hall`; the tick sets 0 outside
  the Hall, 1 on a Hall entry without a command (portal arrivals) and keeps 2
  for the real Hall. On 2103 the Hub is also a DIMENSION (key `zhub`, not
  `hub` - the client folds `hub` into `hall`): the
  native tick sets the same flag 1 there (recognising the realm key) but
  performs no snap - the server places the player at the Hub arrival point.
  On 1602/2001, in OUR Hub (`/hub` or `.hub` while the helper's realm flag
  is 1) the command is swallowed with an `Already in the Hub.` notice: no
  join, no reload, no snap. On 2103 the server owns the reply: the guard
  only stops arming inside OUR Hub (flag 1, realm Hall or hub dimension)
  and forwards the line, so `/hub` in `/edit` reloads the Hub read-only
  without moving the player, `/hub` in the read-only Hub is answered with
  `Already in the Hub.` (no reload), and `/edit` from the read-only Hub is
  never swallowed; `/hub` from Home/another realm (and `/hall` + `/hub`)
  still arms the one-shot snap.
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


# --------------------------------------------------------------------------- #
# build 2001.  The chat-submit path was refactored in 2001: 0x140079310 takes
# (client, text, len), trims the text and then calls the command dispatcher.
# The 1602 hook cluster is gone, so the 2001 hooks sit on that new chain:
#
#   0x14007938D  call trim          <- main hook   (rbx=client, rcx=text, rdx=len)
#   0x1400793A2  test rdx,rdx; je   <- tp hook     (rax=text, rdx=len, rbx=client)
#   0x1400793AB  mov rsi,rax; ...  <- WE router   (same registers)
#   0x1400793BA  call dispatcher
#   0x1400793BF  test al,al; jne    <- back hook
#
# Evidence for every address is in
# .opencode-findings/2001-commands-anchors.md (anchors.md in the main tree).
# --------------------------------------------------------------------------- #
_2001_SHA256 = "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816"

#: 2001 addresses and client fields of the command family.
_H2001 = {
    # chat-submit chain
    "HOOK": 0x14007938D,                    # call 0x1417E3320 (trim)
    "ORIGINAL": bytes.fromhex("e88e9f7601"),
    "RESUME": 0x140079392,
    "TRIM": 0x1417E3320,
    "EPILOGUE": 0x140079808,
    "CHAT_PATH": 0x140079466,
    "PRINTER": 0x1403243D0,
    "MODE_APPLY": 0x140387750,
    "DISPATCHER": 0x1403F6350,
    "TELEPORT": 0x14007C050,
    "REPLACE_HOOK": 0x1400793AB,            # mov rsi,rax ; mov rdi,rdx
    "REPLACE_ORIGINAL": bytes.fromhex("4889c64889d7"),
    "REPLACE_RESUME": 0x1400793B1,
    "TICK_HOOK": 0x14033B87F,               # mov rcx,[r15+0xd6e0]
    "TICK_ORIGINAL": bytes.fromhex("498b8fe0d60000"),
    "TICK_RESUME": 0x14033B886,
    "CLEARCHAT_STR": 0x1426ADE31,
    # caves (see mods/clientside/src/caves.py, status proposed)
    "STUB_ADDRESS": 0x1433C5B54,            # .xdata spare start
    "SPAWN_STUB_ADDRESS": 0x1433CC2FC,      # .idata spare start
    "WE_STUB_ADDRESS": 0x1433DC580,         # .rsrc spare
    "CLEAR_STUB_ADDRESS": 0x1433F6AB0,      # .reloc mapped tail +0x2b0
    "REPLACE_STUB_ADDRESS": 0x1433F6B38,    # .reloc mapped tail +0x338
    "TRAMPOLINE_ADDRESS": 0x1433F6BAA,      # .reloc mapped tail +0x3aa
    "HELPER_ADDRESS": 0x1433F6BD0,          # .reloc mapped tail +0x3d0
    "HELPER_SIZE": 0x430,
    # client fields (anchors findings file, table "Client fields")
    "POSITION": 0x19D9C,
    "PREVIOUS": 0x19DA8,
    "VELOCITY": 0x19DB4,
    "YAW": 0x19DC0,
    "PITCH": 0x19DC4,
    "SPAWN": 0x19EA4,
    "SPAWN_Z": 0x19EAC,
    "RESPAWN": 0x19CAC,
    "RESPAWN_Z": 0x19CB4,
    "REALM": 0x6DC0,
    "COINS": 0xD6E8,
    "FLY_CAP": 0x1A3E9,
    "FLY_TOGGLE": 0x19E57,
}

#: Helper data layout (offsets inside the helper blob).  The data block is at
#: the START of the helper so the code can grow without moving it.
_H2001_DATA = {
    "hall_spawn": 0x00,
    "pending": 0x0C,
    "hub_flag": 0x0E,
    "msg_already": 0x10,
    "msg_fly": 0x26,
    "msg_land": 0x30,
    "msg_nocap": 0x3A,
    "msg_spawn": 0x50,
    "msg_gold": 0x5D,
}
#: Code starts after the data block.
_H2001_CODE = 0x70
_H2001_MSG = {
    "msg_already": b"\xc2\xa7aAlready in the Hub.",
    "msg_fly": b"\xc2\xa7aFlying.",
    "msg_land": b"\xc2\xa77Landed.",
    "msg_nocap": b"\xc2\xa7cYou can't fly here.",
    "msg_spawn": b"\xc2\xa7aRespawned.",
    "msg_gold": b"\xc2\xa7aGold set.",
}
_ARM_TICKS = 0x258


class _Asm:
    """Tiny x86-64 emitter with label fixups for the 2001 stubs."""

    LEA = {"rax": "488d05", "rcx": "488d0d", "rdx": "488d15", "rbx": "488d1d",
           "rsi": "488d35", "rdi": "488d3d", "r8": "4c8d05", "r9": "4c8d0d",
           "r10": "4c8d15", "r11": "4c8d1d", "r12": "4c8d25", "r13": "4c8d2d",
           "r14": "4c8d35", "r15": "4c8d3d"}

    def __init__(self, address):
        self.address = address
        self.code = bytearray()
        self.labels = {}
        self.fixups = []                   # (offset, size, label)
        self.starts = [0]                  # instruction boundaries

    def emit(self, hexstr):
        self.starts.append(len(self.code))
        self.code.extend(bytes.fromhex(hexstr.replace(" ", "")))

    def label(self, name):
        if name in self.labels:
            raise ValueError(f"duplicate label {name}")
        self.labels[name] = len(self.code)

    def jmp(self, label):
        self.code.append(0xE9)
        self.fixups.append((len(self.code), 4, label))
        self.code.extend(b"\x00" * 4)

    def jcc(self, opcode, label):
        self.emit("0f " + opcode)
        self.fixups.append((len(self.code), 4, label))
        self.code.extend(b"\x00" * 4)

    def jcc8(self, opcode, label):
        self.emit(opcode)
        self.fixups.append((len(self.code), 1, label))
        self.code.append(0)

    def call(self, target):
        self.code.append(0xE8)
        if isinstance(target, str):
            self.fixups.append((len(self.code), 4, target))
            self.code.extend(b"\x00" * 4)
        else:
            self.code.extend(struct.pack("<i", target - (self.address + len(self.code) + 4)))

    def lea(self, reg, label):
        self.emit(self.LEA[reg])
        self.fixups.append((len(self.code), 4, label))
        self.code.extend(b"\x00" * 4)

    def finish(self, absolute=None):
        absolute = dict(absolute or {})
        for offset, size, label in self.fixups:
            if label in self.labels:
                target = self.address + self.labels[label]
            else:
                target = absolute[label]
            displacement = target - (self.address + offset + size)
            self.code[offset:offset + size] = struct.pack("<i" if size == 4 else "<b", displacement)
        return bytes(self.code)

    def split_points(self, limit):
        """Logical offsets <= ``limit`` a segment boundary may fall on.

        A boundary is only allowed at an instruction start and when no
        one-byte (``jcc rel8``) fixup crosses it, because a short jump cannot
        reach into another segment.
        """
        spans = [(offset, self.labels[label]) for offset, size, label in self.fixups
                 if size == 1 and label in self.labels]
        starts = set(self.starts) | {len(self.code)}
        return [at for at in sorted(starts)
                if 0 < at <= limit
                and all(not (min(o, t) < at <= max(o, t)) for o, t in spans)]

    def place(self, segments, absolute=None):
        """Resolve fixups across non-contiguous segments and return the pieces.

        ``segments`` is ``[(logical_start, logical_end, physical_start)]``; the
        assembled code is a contiguous logical stream but is stored in several
        caves.  Every internal reference is recomputed against the physical
        addresses, so all jumps stay relative and nothing embeds an absolute
        image pointer.
        """
        absolute = dict(absolute or {})

        def phys(logical):
            for start, end, address in segments:
                if start <= logical < end:
                    return address + (logical - start)
            raise ValueError(f"helper offset {logical:#x} is not placed")

        for offset, size, label in self.fixups:
            target = phys(self.labels[label]) if label in self.labels else absolute[label]
            displacement = target - (phys(offset) + size)
            self.code[offset:offset + size] = struct.pack(
                "<i" if size == 4 else "<b", displacement)
        self._phys = phys
        pieces = []
        for index, (start, end, address) in enumerate(segments):
            blob = bytes(self.code[start:end])
            if end < len(self.code):
                # The logical stream continues in another cave: bridge the
                # fall-through with a rel32 jump appended after the segment.
                nxt = segments[index + 1][2]
                blob += b"\xe9" + struct.pack("<i", nxt - (address + len(blob) + 5))
            pieces.append((address, blob))
        return pieces

    def physical(self, name):
        """Physical address of a label after :meth:`place`."""
        return self._phys(self.labels[name])


def _h2001(name):
    """Absolute VA of a 2001 helper data label (messages, pending word, spawn)."""
    return _H2001["HELPER_ADDRESS"] + _H2001_DATA[name]


def _pad_to(code, offset):
    if len(code) > offset:
        raise ValueError(f"2001 helper code overflows its data at 0x{offset:x} "
                         f"(code 0x{len(code):x})")
    return bytes(code) + bytes(offset - len(code))


def _build_helper_2001(spawn=DEFAULT_HALL_SPAWN):
    """The 2001 helper: slash matching, Hub/Hall snap, /spawn wrapper, tick.

    Entry contract (from the 2001 chain): rsi = text, rdi = length,
    rbx = client.  Exits either to ``RESUME`` with rax/rdx = text/length or to
    the 2001 epilogue after printing.
    """
    values = tuple(float(v) for v in spawn)
    if len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise ValueError("invalid Hall spawn point")
    h = _H2001
    base = h["HELPER_ADDRESS"]
    a = _Asm(base + _H2001_CODE)
    absolute = {name: base + offset for name, offset in _H2001_DATA.items()}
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
    a.jcc("82", "clear")              # jb clear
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
    a.jcc("82", "clear")              # jb clear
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
    a.jcc("84", "mode_creative")       # je
    a.emit("663d2f73")                 # cmp ax, '/s'
    a.jcc("85", "clear")               # jne clear
    a.emit("31d2")                     # xor edx, edx
    a.jmp("apply_mode")
    a.label("mode_creative")
    a.emit("ba01000000")               # mov edx, 1
    a.label("apply_mode")
    a.emit("4889d9")                   # mov rcx, rbx
    a.emit("4531c0")                   # xor r8d, r8d
    a.call("mode_apply")
    a.jmp("epilogue")

    # --- /fly and /hub (length 4) ------------------------------------------ #
    a.label("t_four")
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or eax, 0x20202020
    a.emit("3d2f666c79")               # cmp eax, '/fly'
    a.jcc("84", "fly")                 # je
    a.emit("3d2f687562")               # cmp eax, '/hub'
    a.jcc("85", "clear")               # jne clear
    a.jmp("hub_guard")

    # --- /hall ------------------------------------------------------------- #
    a.label("t_hall")
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or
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
    a.emit("41b8" + struct.pack("<I", len(_H2001_MSG["msg_gold"])).hex())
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
    a.emit("41b8" + struct.pack("<I", len(_H2001_MSG["msg_fly"])).hex())
    a.jmp("fly_print")
    a.label("fly_land")
    a.lea("rdx", "msg_land")
    a.emit("41b8" + struct.pack("<I", len(_H2001_MSG["msg_land"])).hex())
    a.jmp("fly_print")
    a.label("fly_nocap")
    a.lea("rdx", "msg_nocap")
    a.emit("41b8" + struct.pack("<I", len(_H2001_MSG["msg_nocap"])).hex())
    a.label("fly_print")
    a.emit("4889d9")                   # mov rcx, rbx
    a.call("printer")
    a.jmp("epilogue")

    # --- /hub guard and the shared arm -------------------------------------- #
    a.label("hub_guard")
    a.lea("r11", "pending")
    a.emit("83bb" + struct.pack("<I", h["REALM"]).hex() + "01")   # cmp dword [rbx+REALM], 1
    a.jcc("85", "arm")                 # jne arm
    a.emit("41807b0201")               # cmp byte [r11+2], 1
    a.jcc("85", "arm")                 # jne arm
    a.emit("4889d9")                   # mov rcx, rbx
    a.lea("rdx", "msg_already")
    a.emit("41b8" + struct.pack("<I", len(_H2001_MSG["msg_already"])).hex())
    a.call("printer")
    a.jmp("epilogue")
    a.label("hall_mark")
    a.lea("r11", "pending")
    a.emit("41c6430202")               # mov byte [r11+2], 2
    a.jmp("arm")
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
    a.emit("498b8fe0d60000")           # mov rcx, [r15+0xd6e0]   (replayed original)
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

    code = a.finish(absolute)
    blob = bytearray(_H2001_CODE)
    struct.pack_into("<3f", blob, _H2001_DATA["hall_spawn"], *values)
    for name, payload in _H2001_MSG.items():
        at = _H2001_DATA[name]
        blob[at:at + len(payload)] = payload
    spans = [(_H2001_DATA["hall_spawn"], _H2001_DATA["hall_spawn"] + 12),
             (_H2001_DATA["pending"], _H2001_DATA["pending"] + 2),
             (_H2001_DATA["hub_flag"], _H2001_DATA["hub_flag"] + 1)]
    spans += [(_H2001_DATA[n], _H2001_DATA[n] + len(p)) for n, p in _H2001_MSG.items()]
    spans.sort()
    for (start, end), (next_start, _) in zip(spans, spans[1:]):
        if end > next_start:
            raise ValueError("2001 helper data entries overlap")
    if spans[-1][1] > _H2001_CODE:
        raise ValueError("2001 helper data does not fit before the code")
    blob.extend(code)
    if len(blob) > h["HELPER_SIZE"]:
        raise ValueError("2001 helper does not fit its cave")
    return bytes(blob), {name: _H2001_CODE + offset for name, offset in a.labels.items()}


#: Built once at import so the trampoline and the table know the helper's
#: internal entry points (hub guard, gold code, tick).
_HELPER_2001, _HELPER_2001_OFFSETS = _build_helper_2001()


def _h2001_at(name):
    return _H2001["HELPER_ADDRESS"] + _HELPER_2001_OFFSETS[name]


#: The shared local-command table (the pre-dispatch choke point).
#:
#: Every hook in the 2001 chain sits before the dispatcher call except
#: back-command (after it) and god-mode (on the plain-chat path the dispatcher
#: only reaches when it did NOT handle the line), so a locally handled dot
#: command must be claimed here, in the FIRST hook of the chain, before
#: anything is dispatched to the server.  The same scan also runs at the plain
#: chat send site (SEND_HOOK), where T-chat dot commands are actually sent.
#: The table lives in the file-backed zero .pdata padding right after the
#: scan: one 16-byte row per command:
#:
#:     +0  u8  prefix length (0 = unused row)
#:     +1  u8  reserved
#:     +2  10-byte prefix, case-insensitive, WITHOUT the leading '.'/'/'
#:     +12 i32 handler address relative to this row's runtime address
#:
#: The handler is row-relative, never an absolute pointer: patch data is not
#: relocated by the loader, so an absolute handler would break under ASLR.
#:
#: The scan compares text+1 (so `.god` and `/god` are the same command) and
#: requires the next byte to be end-of-text, a space or a tab.  A row is
#: claimed by the mod that owns the handler through its own BUILDS["2001"]
#: table (LOCAL_ROWS), never by slash-prefix itself: slash-prefix only patches
#: the scan code, so row claims can be applied in any mod order.
LOCAL_SCAN_ADDRESS = 0x1431DD710            # file-backed zero .pdata padding
LOCAL_SCAN_ADDRESS = 0x1431DD710            # file-backed zero .pdata padding
#: The row table lives in the .rdata padding cave (0x130 zero bytes): the
#: .pdata cave has no room for more rows next to the miss router, and seven
#: 16-byte rows are 0x70 bytes.
LOCAL_TABLE_ADDRESS = 0x142E0AAB0
LOCAL_ROW_SIZE = 16
LOCAL_TABLE_ROWS = 7
LOCAL_ROWS = {"godmode": 0, "god": 1, "heal": 2, "back": 3, "kill": 4,
              "summon": 5, "s": 6}
#: Miss router (jmp [cont]) and the send-site replay, in the .pdata tail.
MISS_ROUTER_ADDRESS = 0x1431DD7E4
SEND_REPLAY_ADDRESS = 0x1431DD7EA
#: The plain chat send site and its stub: T-chat dot commands go through
#: here (the chain above is not on that path).  Text is [rbx+0x38]/[rbx+0x40],
#: the client is rdi.  The stub lives in the .tls padding after hub-speed's
#: stub (hub-speed marks .tls executable; that mod is in the 2001 roster).
SEND_HOOK = 0x14004FBB5
SEND_ORIGINAL = bytes.fromhex("80bf59c9000000")     # cmp byte [rdi+0xc959],0
SEND_RESUME = 0x14004FBBC
SEND_CLEANUP = 0x14004FF78
SLOT_CLIENT = 0x1433CD1AA
SLOT_SITE = 0x1433CD1B2
SLOT_CONT = 0x1433CD1B8
SEND_STUB_ADDRESS = 0x1433CD1C0
#: Shared handler return router: site 0 returns to the chat epilogue, site 1
#: (plain-chat send) returns to the send function's cleanup without sending.
SHARED_ROUTER_ADDRESS = 0x1433C5BD4
#: T-chat input routing: on the normal chat-submit path (the big function
#: 0x14004A320..0x140054846) the line only enters the command chain when its
#: first byte is '/'.  This hook widens that test to '.' too, so dot commands
#: typed in the ordinary chat box reach the chain above unchanged.
#:
#:    0x14004D9A3  test r15,r15 ; je chat
#:    0x14004D9AC  cmp byte [r14], '/'      <- hook (10 bytes)
#:    0x14004D9B0  jne chat
#:    0x14004D9B6  mov rcx,rdi ; mov rdx,r14 ; mov r8,r15 ; call 0x140079310
#:    0x14004D9C4  jmp 0x14004FF78
#:    0x14004DE90  chat: trim, build the message, ... send at 0x14004FBB5
ROUTE_HOOK = 0x14004D9AC
ROUTE_ORIGINAL = bytes.fromhex("41803e2f0f85da040000")  # cmp byte [r14],'/' ; jne chat
ROUTE_COMMAND = 0x14004D9B6                     # the stock command-path block
ROUTE_CHAT = 0x14004DE90                        # the stock plain-chat path
#: The routing stub sits right after the shared handler router in .xdata
#: (file-backed spare ends at +0xAC, so the stub is 0x12 bytes at most).
ROUTE_STUB_ADDRESS = _H2001["STUB_ADDRESS"] + 0x9A
#: Declined dot-command forwarding.  After the dispatcher returns false the
#: stock chain shows a non-'/' line locally at 0x140079466 (it calls the chat
#: append 0x1403243D0, not the network send).  On 1602 the dispatcher itself
#: forwarded dot commands; on 2001 it does not, so a dot line no local handler
#: consumed must take the stock plain-chat send (0x14004DE90) instead.
#:
#:    0x14004D9BF  call 0x140079310     <- call hook (5 bytes)
#:    0x14004D9C4  jmp 0x14004FF78
#:    0x140079466  chat display path
#:    0x14007946E  mov [rsp+0x3c0], rax  <- mark hook (8 bytes)
#:
#: The call stub saves the client, clears the marker, calls the chain and then
#: either sends the line (marker set) or runs the cleanup.  The mark stub sets
#: the marker only for a line whose first byte is '.'.
DECLINE_CALL_HOOK = 0x14004D9BF
DECLINE_CALL_ORIGINAL = bytes.fromhex("e84cb90200")   # call 0x140079310
DECLINE_MARK_HOOK = 0x14007946E
DECLINE_MARK_ORIGINAL = bytes.fromhex("48898424c0030000")  # mov [rsp+0x3c0], rax
DECLINE_MARK_RESUME = 0x140079476
DECLINE_CLEANUP = 0x14004FF78
DECLINE_SEND = 0x14004DE90
#: Both stubs live in the runtime-verified .text padding; the marker byte and
#: the saved client pointer sit after them.
DECLINE_MARK_STUB_ADDRESS = 0x1425E2110 + 0x62
DECLINE_CALL_STUB_ADDRESS = 0x1425E2110 + 0xA0
DECLINE_CLIENT_ADDRESS = 0x1425E2110 + 0xD8
DECLINE_FLAG_ADDRESS = 0x1425E2110 + 0xE0
DECLINE_LEN_ADDRESS = 0x1425E2110 + 0xE8
#: The stock dispatcher 0x1403F6350 claims dot commands: for text not starting
#: with '/' it returns 1 without doing anything (traced live: `.zzz` and `.hub`
#: both leave it with rax=1 and the chain jumps to the epilogue, so the chat
#: send is never reached).  Every command it really handles is compared as a
#: '/'-prefixed token, so a dot line can never match one.  This hook makes the
#: dispatcher decline dot lines (return 0), which puts them back on the stock
#: "not a command" path that ends in the plain-chat send.
DISPATCH_HOOK = 0x1403F6350
DISPATCH_ORIGINAL = bytes.fromhex("415741564155")   # push r15 ; push r14 ; push r13
DISPATCH_REPLAY = 0x1403F6356
DISPATCH_STUB_ADDRESS = 0x1433CD010 + 0x1C0


def make_local_row(index, prefix, handler, table_address=LOCAL_TABLE_ADDRESS):
    """One 16-byte local-command table row (see the table layout above).

    The handler is stored as a signed 32-bit offset from the row's own runtime
    address, never as an absolute pointer: the loader relocates code, not
    patch data, so an absolute handler crashes under ASLR.  ``table_address``
    is the row table of the target build (each build's table lives in its own
    cave).
    """
    prefix = bytes(prefix).lower()
    if not 1 <= len(prefix) <= 10:
        raise ValueError("a local-command prefix must be 1..10 bytes")
    row_address = table_address + index * LOCAL_ROW_SIZE
    delta = handler - row_address
    if not -0x80000000 <= delta < 0x80000000:
        raise ValueError("local-command handler is out of int32 range")
    return (bytes([len(prefix), 0]) + prefix.ljust(10, b"\0")
            + struct.pack("<i", delta))


def _make_local_scan(cont_address):
    """Scan the local-command table; a hit jumps to the row's handler.

    Entry contract is the 2001 chain's (rsi = text, rdi = len, rbx = client).
    A miss jumps to `cont_address`, the rest of the main stub, with rsi/rdi/rbx
    untouched.  rax/rcx/rdx/r8-r11 are scratch.
    """
    a = _Asm(LOCAL_SCAN_ADDRESS)
    a.emit("803e2e")                   # cmp byte [rsi], '.'
    a.jcc8("74", "first")              # je first
    a.emit("803e2f")                   # cmp byte [rsi], '/'
    a.jcc8("75", "nomatch")            # jne nomatch
    a.label("first")
    a.lea("r10", "table")              # lea r10, [rip+table]
    a.emit("41bb" + struct.pack("<I", LOCAL_TABLE_ROWS).hex())  # mov r11d, rows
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
    return a.finish({"miss": MISS_ROUTER_ADDRESS, "table": LOCAL_TABLE_ADDRESS,
                     "client_slot": SLOT_CLIENT})


_MAIN_STUB_2001 = {}


def _make_main_stub_2001(routing=ROUTING_LOCAL):
    """Thin chat-submit stub: trim, local table, then the helper/trampoline."""
    if routing in _MAIN_STUB_2001:
        return _MAIN_STUB_2001[routing][0]
    h = _H2001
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
    a.code.extend(b"\x00" * 4)          # mov [rip+cont_slot], rax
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
    stub = a.finish({"resume_abs": h["RESUME"], "helper_abs": h["HELPER_ADDRESS"] + _H2001_CODE,
                     "trampoline_abs": h["TRAMPOLINE_ADDRESS"],
                     "we_stub_abs": h["WE_STUB_ADDRESS"],
                     "scan": LOCAL_SCAN_ADDRESS,
                     "client_slot": SLOT_CLIENT,
                     "site_slot": SLOT_SITE,
                     "cont_slot": SLOT_CONT})
    if len(stub) > 0xAC:
        raise ValueError("2001 slash stub does not fit the .xdata spare")
    _MAIN_STUB_2001[routing] = (stub, h["STUB_ADDRESS"] + a.labels["cont"])
    return stub


_make_main_stub_2001(ROUTING_LOCAL)
_LOCAL_SCAN_2001 = _make_local_scan(_MAIN_STUB_2001[ROUTING_LOCAL][1])


def _make_miss_router_2001():
    """Continue a scan miss at the continuation stored by the entry stub."""
    a = _Asm(MISS_ROUTER_ADDRESS)
    a.emit("ff25")
    a.fixups.append((len(a.code), 4, "cont_slot"))
    a.code.extend(b"\x00" * 4)          # jmp qword [rip+cont_slot]
    return a.finish({"cont_slot": SLOT_CONT})


def _make_send_replay_2001():
    """Replay the plain-chat send instruction the send hook displaced."""
    a = _Asm(SEND_REPLAY_ADDRESS)
    a.emit("488b3d")
    a.fixups.append((len(a.code), 4, "client_slot"))
    a.code.extend(b"\x00" * 4)          # mov rdi, [rip+client_slot]
    a.emit("80bf59c9000000")           # cmp byte [rdi+0xc959], 0
    a.jmp("resume")
    return a.finish({"client_slot": SLOT_CLIENT, "resume": SEND_RESUME})


def _make_send_stub_2001():
    """Claim local commands at the plain chat send site (T-chat path)."""
    a = _Asm(SEND_STUB_ADDRESS)
    a.emit("48893d")
    a.fixups.append((len(a.code), 4, "client_slot"))
    a.code.extend(b"\x00" * 4)          # mov [rip+client_slot], rdi
    a.emit("c605")
    a.fixups.append((len(a.code), 4, "site_slot"))
    a.code.extend(b"\x00" * 4 + b"\x01")  # mov byte [rip+site_slot], 1
    a.lea("rax", "replay")
    a.emit("488905")
    a.fixups.append((len(a.code), 4, "cont_slot"))
    a.code.extend(b"\x00" * 4)          # mov [rip+cont_slot], rax
    a.emit("488b7338")                 # mov rsi, [rbx+0x38]  text
    a.emit("488b7b40")                 # mov rdi, [rbx+0x40]  length
    a.jmp("scan")
    return a.finish({"client_slot": SLOT_CLIENT, "site_slot": SLOT_SITE,
                     "cont_slot": SLOT_CONT, "scan": LOCAL_SCAN_ADDRESS,
                     "replay": SEND_REPLAY_ADDRESS})


def _make_send_hook_2001():
    return (b"\xe9" + struct.pack("<i", SEND_STUB_ADDRESS - (SEND_HOOK + 5))
            + b"\x90" * (len(SEND_ORIGINAL) - 5))


def _make_route_stub_2001():
    """Widen the chat-submit first-byte test from '/' to '/' or '.'.

    Entered with r14 = text pointer, r15 = length.  The original code after
    the displaced compare/branch is reused unchanged: a command line goes to
    ROUTE_COMMAND (which calls the chain and then the cleanup), everything
    else to ROUTE_CHAT (the plain chat send).  Only `al` is clobbered.
    """
    a = _Asm(ROUTE_STUB_ADDRESS)
    a.emit("418a06")                   # mov al, [r14]
    a.emit("24fe")                     # and al, 0xfe   ('/'=0x2f, '.'=0x2e)
    a.emit("3c2e")                     # cmp al, 0x2e
    a.jcc("85", "chat")                # jne chat
    a.jmp("command")
    stub = a.finish({"chat": ROUTE_CHAT, "command": ROUTE_COMMAND})
    if ROUTE_STUB_ADDRESS + len(stub) > _H2001["STUB_ADDRESS"] + 0xAC:
        raise ValueError("2001 chat-route stub overruns the .xdata file-backed spare")
    return stub


def _make_route_jump_2001():
    jump = relative(b"\xe9", ROUTE_HOOK, ROUTE_STUB_ADDRESS)
    return jump + b"\x90" * (len(ROUTE_ORIGINAL) - len(jump))


def _make_decline_mark_stub_2001():
    """Set the decline marker when the local chat-display path gets a dot line.

    Entered at 0x14007946E with [rsp+0x190] = trimmed text pointer.  The
    displaced store is replayed and control resumes at 0x140079476.
    """
    a = _Asm(DECLINE_MARK_STUB_ADDRESS)
    a.emit("488b842490010000")         # mov rax, [rsp+0x190]  text
    a.emit("80382e")                  # cmp byte [rax], '.'
    a.jcc8("75", "replay")            # jne replay
    a.emit("c605")                    # mov byte [rip+flag], 1
    disp = DECLINE_FLAG_ADDRESS - (DECLINE_MARK_STUB_ADDRESS + len(a.code) + 5)
    a.code.extend(struct.pack("<i", disp) + b"\x01")
    a.label("replay")
    a.emit("488b842498010000")         # mov rax, [rsp+0x198]  length
    a.emit("488905")
    a.fixups.append((len(a.code), 4, "len"))
    a.code.extend(b"\x00" * 4)         # mov [rip+len], rax
    a.emit("488d842490010000")         # lea rax, [rsp+0x190]
    a.emit("48898424c0030000")         # mov [rsp+0x3c0], rax (displaced)
    a.jmp("resume")
    return a.finish({"resume": DECLINE_MARK_RESUME, "len": DECLINE_LEN_ADDRESS})


def _make_decline_call_stub_2001():
    """Call the chain, then forward a declined dot line to the stock chat send.

    Entered at 0x14004D9BF with rdi = client, r14 = text, r15 = length (the
    chain preserves the callee-saved r14/r15).  The original `call` and
    `jmp 0x14004FF78` are replaced as a pair.
    """
    a = _Asm(DECLINE_CALL_STUB_ADDRESS)
    a.emit("48893d")
    a.fixups.append((len(a.code), 4, "client"))
    a.code.extend(b"\x00" * 4)         # mov [rip+client], rdi
    a.emit("c605")                    # mov byte [rip+flag], 0
    disp = DECLINE_FLAG_ADDRESS - (DECLINE_CALL_STUB_ADDRESS + len(a.code) + 5)
    a.code.extend(struct.pack("<i", disp) + b"\x00")
    a.call("chain")                   # call 0x140079310
    a.emit("803d")                    # cmp byte [rip+flag], 0
    disp = DECLINE_FLAG_ADDRESS - (DECLINE_CALL_STUB_ADDRESS + len(a.code) + 5)
    a.code.extend(struct.pack("<i", disp) + b"\x00")
    a.jcc("84", "cleanup")            # je cleanup
    a.emit("488b3d")
    a.fixups.append((len(a.code), 4, "client"))
    a.code.extend(b"\x00" * 4)         # mov rdi, [rip+client]
    a.emit("4c8b3d")
    a.fixups.append((len(a.code), 4, "len"))
    a.code.extend(b"\x00" * 4)         # mov r15, [rip+len]
    a.jmp("send")
    a.label("cleanup")
    a.jmp("cleanup_abs")
    return a.finish({"client": DECLINE_CLIENT_ADDRESS, "flag": DECLINE_FLAG_ADDRESS,
                     "len": DECLINE_LEN_ADDRESS,
                     "chain": 0x140079310, "send": DECLINE_SEND,
                     "cleanup_abs": DECLINE_CLEANUP})


def _make_decline_mark_jump_2001():
    jump = relative(b"\xe9", DECLINE_MARK_HOOK, DECLINE_MARK_STUB_ADDRESS)
    return jump + b"\x90" * (len(DECLINE_MARK_ORIGINAL) - len(jump))


def _make_decline_call_jump_2001():
    return relative(b"\xe9", DECLINE_CALL_HOOK, DECLINE_CALL_STUB_ADDRESS)


def _make_dispatch_stub_2001():
    """Make the dispatcher decline dot lines.

    Entered instead of the dispatcher prologue with rdx = text pointer.  The
    three displaced pushes are replayed for the normal path; a dot line
    returns 0 immediately (no frame was set up, so a plain `ret` is the
    dispatcher's own return to the chain).
    """
    a = _Asm(DISPATCH_STUB_ADDRESS)
    a.emit("803a2e")                  # cmp byte [rdx], '.'
    a.jcc8("75", "real")              # jne real
    a.emit("31c0")                   # xor eax, eax
    a.emit("c3")                     # ret
    a.label("real")
    a.emit("4157")                   # push r15
    a.emit("4156")                   # push r14
    a.emit("4155")                   # push r13
    a.jmp("replay")
    return a.finish({"replay": DISPATCH_REPLAY})


def _make_dispatch_jump_2001():
    jump = relative(b"\xe9", DISPATCH_HOOK, DISPATCH_STUB_ADDRESS)
    return jump + b"\x90" * (len(DISPATCH_ORIGINAL) - len(jump))


_MISS_ROUTER_2001 = _make_miss_router_2001()
_SEND_REPLAY_2001 = _make_send_replay_2001()
_SEND_STUB_2001 = _make_send_stub_2001()
_ROUTE_STUB_2001 = _make_route_stub_2001()
_DECLINE_MARK_STUB_2001 = _make_decline_mark_stub_2001()
_DECLINE_CALL_STUB_2001 = _make_decline_call_stub_2001()
_DISPATCH_STUB_2001 = _make_dispatch_stub_2001()


def _make_shared_router_2001():
    """Handler return: chain -> chat epilogue, send site -> send cleanup."""
    a = _Asm(SHARED_ROUTER_ADDRESS)
    a.emit("803d")
    a.fixups.append((len(a.code), 4, "site_slot"))
    a.code.extend(b"\x00" * 4 + b"\x00")  # cmp byte [rip+site_slot], 0
    a.jcc8("75", "send")               # jne send
    a.jmp("chat_epilogue")
    a.label("send")
    a.emit("c605")
    a.fixups.append((len(a.code), 4, "site_slot"))
    a.code.extend(b"\x00" * 4 + b"\x00")  # mov byte [rip+site_slot], 0
    a.jmp("send_cleanup")
    return a.finish({"site_slot": SLOT_SITE, "chat_epilogue": _H2001["EPILOGUE"],
                     "send_cleanup": SEND_CLEANUP})


_SHARED_ROUTER_2001 = _make_shared_router_2001()


def _make_trampoline_2001():
    """Divert a bare `.hub` (non-slash text) to the helper's Hub guard."""
    a = _Asm(_H2001["TRAMPOLINE_ADDRESS"])
    a.emit("803e2e")                   # cmp byte [rsi], '.'
    a.jcc8("75", "resume")             # jne resume
    a.emit("4883ff04")                 # cmp rdi, 4
    a.jcc8("75", "resume")             # jne resume
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or eax, 0x20202020
    a.emit("3d2e687562")               # cmp eax, '.hub'
    a.jcc8("75", "resume")             # jne resume
    a.jmp("hub_guard")
    a.label("resume")
    # 0x140079392 expects rax = text, rdx = len; the helper's resume exit
    # restores both from rsi/rdi (this path loaded eax for its comparisons).
    a.jmp("restore_resume")
    return a.finish({"restore_resume": _h2001_at("resume"), "hub_guard": _h2001_at("hub_guard")})


def _make_clear_stub_2001():
    """`/clearchat` passes through; `/cc` and `/cls` call the stock dispatcher."""
    h = _H2001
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
    # resume at 0x140079392 with rax = text, rdx = len: the comparisons above
    # clobbered eax, so go through the helper's restoring exit.
    a.jmp("restore_resume")
    a.label("alias")
    a.emit("4889d9")                   # mov rcx, rbx
    a.lea("rdx", "clearchat")
    a.emit("41b80a000000")             # mov r8d, 10
    a.call(h["DISPATCHER"])
    a.jmp("epilogue")
    return a.finish({"restore_resume": _h2001_at("resume"), "epilogue": h["EPILOGUE"],
                     "clearchat": h["CLEARCHAT_STR"]})


def _make_we_stub_2001():
    """`//set`, `//undo`, `//pos1`, `//pos2` (already shifted to one slash)."""
    h = _H2001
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


def _make_router_2001(routing=ROUTING_LOCAL):
    """`/replace`, `/copy`, `/paste` (shifted from `//...`) go to the dot path."""
    h = _H2001
    a = _Asm(h["REPLACE_STUB_ADDRESS"])
    a.emit("4889c6")                   # mov rsi, rax   (replayed original)
    a.emit("4889d7")                   # mov rdi, rdx
    if routing == ROUTING_SERVER:
        a.jmp("resume")
        return a.finish({"resume": h["REPLACE_RESUME"]})
    if routing != ROUTING_LOCAL:
        raise ValueError(f"unknown WorldEdit routing: {routing!r}")
    a.emit("4883ff05")                 # cmp rdi, 5
    a.jcc8("72", "resume")             # jb resume
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or
    a.emit("3d2f636f70")               # cmp eax, '/cop'
    a.jcc8("74", "copy")               # je
    a.emit("3d2f706173")               # cmp eax, '/pas'
    a.jcc8("74", "paste")              # je
    a.emit("3d2f726570")               # cmp eax, '/rep'
    a.jcc8("75", "resume")             # jne
    a.emit("4883ff08")                 # cmp rdi, 8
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
    a.emit("4883ff06")                 # cmp rdi, 6
    a.jcc8("72", "resume")             # jb
    a.emit("0fb74604")                 # movzx eax, word [rsi+4]
    a.emit("660d2020")                 # or ax, 0x2020
    a.emit("663d7465")                 # cmp ax, 'te'
    a.jcc8("75", "resume")             # jne
    a.label("hit")
    a.emit("c6062e")                   # mov byte [rsi], '.'
    a.jmp("chat")
    a.label("resume")
    a.jmp("resume_abs")
    return a.finish({"resume_abs": h["REPLACE_RESUME"], "chat": h["CHAT_PATH"]})


def _spawn_facing(h):
    """The two stores that give /spawn the /hub facing (2026-12-30, the user: "make
    /spawn actually rotate the same way as our /hub does"): yaw +pi/2 and pitch 0,
    with ``rbx`` = client - the values the /hub snap tick writes (HALL_SPAWN_YAW,
    HALL_SPAWN_PITCH; 0x3FC90FDB is +pi/2 as f32)."""
    return ("c783" + struct.pack("<I", h["YAW"]).hex() + "db0fc93f"        # mov dword [rbx+YAW], pi/2
            + "c783" + struct.pack("<I", h["PITCH"]).hex() + "00000000")   # mov dword [rbx+PITCH], 0


def _make_spawn_stub_2001():
    """Teleport to the stored spawn point and reset the known player state."""
    h = _H2001
    a = _Asm(h["SPAWN_STUB_ADDRESS"])
    a.emit("4989d8")                   # mov r8, rbx
    a.emit("f20f1083" + struct.pack("<I", h["SPAWN"]).hex())       # movsd xmm0, [rbx+SPAWN]
    a.emit("f30f108b" + struct.pack("<I", h["SPAWN_Z"]).hex())     # movss xmm1, [rbx+SPAWN_Z]
    a.emit("0f1383" + struct.pack("<I", h["POSITION"]).hex())      # movlps [rbx+POSITION], xmm0
    a.emit("f30f118b" + struct.pack("<I", h["POSITION"] + 8).hex())  # movss [rbx+POS+8], xmm1
    a.emit("0f1383" + struct.pack("<I", h["PREVIOUS"]).hex())      # movlps [rbx+PREV], xmm0
    a.emit("f30f118b" + struct.pack("<I", h["PREVIOUS"] + 8).hex())  # movss [rbx+PREV+8], xmm1
    a.emit("0f57d2")                   # xorps xmm2, xmm2
    a.emit("48c783" + struct.pack("<I", h["VELOCITY"]).hex() + "00000000")   # mov qword [vel],0
    a.emit("c783" + struct.pack("<I", h["VELOCITY"] + 8).hex() + "00000000")  # mov dword [vel+8],0
    a.emit(_spawn_facing(h))   # the /hub facing: yaw +pi/2, pitch 0 (2026-12-30)
    a.emit("c783" + struct.pack("<I", 0x19DE8).hex() + "00000000")
    a.emit("48c783" + struct.pack("<I", 0x193B8).hex() + "00000000")
    a.emit("0f1193" + struct.pack("<I", 0x19B68).hex())            # movups [rbx+0x19b68], xmm2
    a.emit("0f1193" + struct.pack("<I", 0x19B78).hex())
    a.emit("0f1193" + struct.pack("<I", 0x19B88).hex())
    a.emit("48c783" + struct.pack("<I", 0x19B98).hex() + "00000000")
    a.emit("c783" + struct.pack("<I", 0x19D94).hex() + "ffffffff")
    a.emit("48c783" + struct.pack("<I", 0x19E44).hex() + "00000000")
    a.emit("c783" + struct.pack("<I", 0x19E4C).hex() + "00000000")
    a.emit("4889d9")                   # mov rcx, rbx
    a.lea("rdx", "msg_spawn")
    a.emit("41b8" + struct.pack("<I", len(_H2001_MSG["msg_spawn"])).hex())
    a.call(h["PRINTER"])
    a.jmp("epilogue")
    return a.finish({"msg_spawn": _h2001("msg_spawn"), "epilogue": h["EPILOGUE"]})


def _make_gold_jump_2001():
    """The .idata gold slot: jump to the real gold code in the helper."""
    at = _H2001["SPAWN_STUB_ADDRESS"] + len(_make_spawn_stub_2001())
    return b"\xe9" + struct.pack("<i", _h2001_at("gold") - (at + 5))


def _make_hook_jump_2001():
    h = _H2001
    return b"\xe9" + struct.pack("<i", h["STUB_ADDRESS"] - (h["HOOK"] + 5))


def _make_replace_jump_2001():
    h = _H2001
    jump = b"\xe9" + struct.pack("<i", h["REPLACE_STUB_ADDRESS"] - (h["REPLACE_HOOK"] + 5))
    return jump + b"\x90" * (len(h["REPLACE_ORIGINAL"]) - len(jump))


def _make_tick_jump_2001():
    h = _H2001
    at = h["TICK_HOOK"]
    jump = b"\xe9" + struct.pack("<i", _h2001_at("tick") - (at + 5))
    return jump + b"\x90" * (len(h["TICK_ORIGINAL"]) - len(jump))


def _make_helper_2001(spawn=DEFAULT_HALL_SPAWN):
    return _build_helper_2001(spawn)[0]


# --------------------------------------------------------------------------- #
# build 2103.  Same command chain as 2001 (the chat-submit function at
# 0x1400788F0 is the 2001 0x140079310 shifted by -0xA20), but the client struct
# grew, the .reloc mapped tail shrank from 0x800 to 0x600 and the helper no
# longer fits next to the other chain stubs.  Every anchor below was re-derived
# from the 2103 exe; see docs/builds/2103/commands-anchors.md.
# --------------------------------------------------------------------------- #
_2103_SHA256 = "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada"

#: 2103 addresses, client fields and cave slots of the command family.
_H2103 = {
    # --- chat-submit chain (2001 0x140079310 - 0xA20) --------------------- #
    "HOOK": 0x14007896D,                   # call 0x1414DC850 (trim)
    "ORIGINAL": bytes.fromhex("e8de3e4601"),
    "RESUME": 0x140078972,
    "TRIM": 0x1414DC850,
    "EPILOGUE": 0x140078DE8,
    "CHAT_PATH": 0x140078A46,
    "PRINTER": 0x14032BDB0,
    "MODE_APPLY": 0x14038EC40,
    "DISPATCHER": 0x1404000B0,
    "CHAIN": 0x1400788F0,                   # chat-submit entry (call target)
    "REPLACE_HOOK": 0x14007898B,            # mov rsi,rax ; mov rdi,rdx
    "REPLACE_ORIGINAL": bytes.fromhex("4889c64889d7"),
    "REPLACE_RESUME": 0x140078991,
    "TICK_HOOK": 0x1403434EF,               # mov rcx,[r15+0xd6f0]
    "TICK_ORIGINAL": bytes.fromhex("498b8ff0d60000"),
    "TICK_RESUME": 0x1403434F6,
    "CLEARCHAT_STR": 0x142710E39,           # first /clearchat copy
    # --- T-chat input routing (inside 0x14004A810..0x140054D34) ----------- #
    "ROUTE_HOOK": 0x14004CE90,              # cmp byte [r14],'/'
    "ROUTE_ORIGINAL": bytes.fromhex("41803e2f0f85d7040000"),
    "ROUTE_COMMAND": 0x14004CE9A,           # mov rcx,rdi ; ...
    "ROUTE_CHAT": 0x14004D371,              # plain-chat path
    "DECLINE_CALL_HOOK": 0x14004CEA3,       # call 0x1400788F0
    "DECLINE_CALL_ORIGINAL": bytes.fromhex("e848ba0200"),
    "DECLINE_MARK_HOOK": 0x140078A4E,       # mov [rsp+0x3c0], rax
    "DECLINE_MARK_ORIGINAL": bytes.fromhex("48898424c0030000"),
    "DECLINE_MARK_RESUME": 0x140078A56,
    "DECLINE_CLEANUP": 0x14004F45F,
    "DECLINE_SEND": 0x14004D371,
    # --- plain send site (kept for the key set; not installed) ------------- #
    "SEND_HOOK": 0x14004F083,               # cmp byte [rdi+0xc969],0
    "SEND_ORIGINAL": bytes.fromhex("80bf69c9000000"),
    "SEND_RESUME": 0x14004F08A,
    "SEND_CLEANUP": 0x14004F45F,
    # --- dispatcher entry -------------------------------------------------- #
    "DISPATCH_HOOK": 0x1404000B0,           # push r15 ; push r14 ; push r13
    "DISPATCH_ORIGINAL": bytes.fromhex("415741564155"),
    "DISPATCH_REPLAY": 0x1404000B6,
    # --- caves ------------------------------------------------------------- #
    # .xdata spare (0x143432868, file-backed zero 0x198)
    "STUB_ADDRESS": 0x143432868,           # main stub                +0x00
    "SHARED_ROUTER_ADDRESS": 0x1434328E8,  # handler return router    +0x80
    "ROUTE_STUB_ADDRESS": 0x143432902,     # T-chat routing stub      +0x9A
    # .reloc mapped tail (0x143463A00, 0x600; tp +0, god +0x110)
    "CLEAR_STUB_ADDRESS": 0x143463D00,     # +0x300
    "REPLACE_STUB_ADDRESS": 0x143463D98,   # +0x398
    "TRAMPOLINE_ADDRESS": 0x143463E27,     # +0x427
    "DECLINE_MARK_STUB_ADDRESS": 0x143463E60,   # +0x460
    "DECLINE_CALL_STUB_ADDRESS": 0x143463E98,   # +0x498
    "DECLINE_CLIENT_ADDRESS": 0x143463ED0,      # +0x4D0
    "DECLINE_FLAG_ADDRESS": 0x143463ED8,        # +0x4D8
    "DECLINE_LEN_ADDRESS": 0x143463EE0,         # +0x4E0
    # .idata spare (0x143439318, file-backed zero 0xE8)
    "SPAWN_STUB_ADDRESS": 0x143439318,
    # .rsrc spare (0x143449580, 0x80)
    "WE_STUB_ADDRESS": 0x143449580,
    # .pdata spare (0x143246C40, 0xF0)
    "LOCAL_SCAN_ADDRESS": 0x143246C40,     # +0x00
    "SEND_REPLAY_ADDRESS": 0x143246CBA,    # +0x7A
    "SEND_STUB_ADDRESS": 0x143246CD0,      # +0x90
    "MISS_ROUTER_ADDRESS": 0x143246D00,    # +0xC0
    # .rdata spare (0x142EC53AC, 0x130)
    "LOCAL_TABLE_ADDRESS": 0x142EC53AC,    # +0x00, 7 rows
    "HELPER_DATA_ADDRESS": 0x142EC541C,    # +0x70, helper data block
    # .tls spare (0x14343A010, 0x1F0)
    "SLOT_CLIENT": 0x14343A1AA,            # +0x19A
    "SLOT_SITE": 0x14343A1B2,              # +0x1A2
    "SLOT_CONT": 0x14343A1B8,              # +0x1A8
    "DISPATCH_STUB_ADDRESS": 0x14343A1D0,  # +0x1C0
    # --- table shape ------------------------------------------------------- #
    "LOCAL_ROW_SIZE": 16,
    "LOCAL_TABLE_ROWS": 7,
    # --- helper code caves, in placement order ----------------------------- #
    # The 2103 helper code (0x3B0) is larger than any single free cave left
    # next to the other chain stubs, so it is assembled as one logical stream
    # and placed across these zero runs.  Every internal reference is rel32
    # and recomputed against the physical addresses.
    "HELPER_CAVES": (
        (0x143463EE8, 0x118),              # .reloc tail +0x4E8
        (0x143432918, 0xE8),               # .xdata +0xB0
        (0x1426DE940, 0xC0),               # .data padding
        (0x142EC548C, 0x50),               # .rdata padding +0xE0
        (0x1434393D8, 0x28),               # .idata +0xC0
        (0x143246D06, 0x2A),               # .pdata +0xC6 (after the miss router)
        (0x1434495DF, 0x21),               # .rsrc +0x5F
        (0x142645970, 0x90),               # .text padding
    ),
    # --- client fields ----------------------------------------------------- #
    # position/previous/velocity/yaw/pitch/spawn/respawn: the 0x19xxx block is
    # 0x60 lower than 2001 (proved by aligning mode_apply and the chain);
    # realm -0xC0, coins +0x10, fly capability -0x60.
    "POSITION": 0x19D3C,
    "PREVIOUS": 0x19D48,
    "VELOCITY": 0x19D54,
    "YAW": 0x19D60,
    "PITCH": 0x19D64,
    "SPAWN": 0x19E44,
    "SPAWN_Z": 0x19E4C,
    "RESPAWN": 0x19C4C,
    "RESPAWN_Z": 0x19C54,
    "REALM": 0x6D00,
    # Current realm key String (Vec layout cap +0, ptr +8, len +0x10): the
    # native tick recognises the Hub DIMENSION by key `zhub`.
    "REALM_KEY_PTR": 0x6D10,
    "REALM_KEY_LEN": 0x6D18,
    "COINS": 0xD6F8,
    "FLY_CAP": 0x1A389,
    "FLY_TOGGLE": 0x19DF7,
}

#: The helper's data layout is internal to the blob, so it is shared with 2001.
_H2103_DATA = _H2001_DATA
_H2103_CODE = _H2001_CODE
_H2103_MSG = _H2001_MSG


def _build_helper_2103(spawn=DEFAULT_HALL_SPAWN):
    """The 2103 helper, split over three caves (see ``_H2103`` cave slots).

    Returns ``(pieces, offsets)``: ``pieces`` is ``[(VA, bytes)]`` and
    ``offsets`` maps every internal label to its physical address.  The logical
    code is emitted as one stream, then placed in .reloc tail, .idata spare and
    .xdata spare; rel32 fields are recomputed across the segment boundaries.
    """
    values = tuple(float(v) for v in spawn)
    if len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise ValueError("invalid Hall spawn point")
    h = _H2103
    a = _Asm(0)                            # logical stream, physical later
    absolute = {name: h["HELPER_DATA_ADDRESS"] + offset
                for name, offset in _H2103_DATA.items()}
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
    a.jcc("84", "mode_creative")       # je
    a.emit("663d2f73")                 # cmp ax, '/s'
    a.jcc("85", "clear")               # jne clear
    a.emit("31d2")                     # xor edx, edx
    a.jmp("apply_mode")
    a.label("mode_creative")
    a.emit("ba01000000")               # mov edx, 1
    a.label("apply_mode")
    a.emit("4889d9")                   # mov rcx, rbx
    a.emit("4531c0")                   # xor r8d, r8d
    a.call("mode_apply")
    a.jmp("epilogue")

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
    a.emit("41b8" + struct.pack("<I", len(_H2103_MSG["msg_gold"])).hex())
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
    a.emit("41b8" + struct.pack("<I", len(_H2103_MSG["msg_fly"])).hex())
    a.jmp("fly_print")
    a.label("fly_land")
    a.lea("rdx", "msg_land")
    a.emit("41b8" + struct.pack("<I", len(_H2103_MSG["msg_land"])).hex())
    a.jmp("fly_print")
    a.label("fly_nocap")
    a.lea("rdx", "msg_nocap")
    a.emit("41b8" + struct.pack("<I", len(_H2103_MSG["msg_nocap"])).hex())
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
        raise ValueError(f"2103 helper code 0x{len(a.code):x} does not fit the "
                         f"available zero caves (placed 0x{placed:x})")
    pieces = a.place(segments, absolute)
    offsets = {name: a.physical(name) for name in a.labels}
    return pieces, offsets


_HELPER_2103_PIECES, _HELPER_2103_OFFSETS = _build_helper_2103()
#: The helper's mutable data block (Hall spawn, pending snap, Hub flag, messages)
#: lives in the .rdata padding after the local-command table.
_HELPER_2103_DATA_BLOCK = bytearray(_H2103_CODE)
struct.pack_into("<3f", _HELPER_2103_DATA_BLOCK, _H2103_DATA["hall_spawn"], *DEFAULT_HALL_SPAWN)
for _name, _payload in _H2103_MSG.items():
    _at = _H2103_DATA[_name]
    _HELPER_2103_DATA_BLOCK[_at:_at + len(_payload)] = _payload


def _h2103_at(name):
    return _HELPER_2103_OFFSETS[name]


def _make_helper_2103(spawn=DEFAULT_HALL_SPAWN):
    """The helper patches ``[(VA, bytes)]`` for the 2103 layout."""
    pieces, _offsets = _build_helper_2103(spawn)
    data = bytearray(_HELPER_2103_DATA_BLOCK)
    struct.pack_into("<3f", data, _H2103_DATA["hall_spawn"], *spawn)
    return pieces + [(_H2103["HELPER_DATA_ADDRESS"], bytes(data))]


_MAIN_STUB_2103 = {}


def _make_main_stub_2103(routing=ROUTING_LOCAL):
    """Thin chat-submit stub for 2103 (same shape as the 2001 one)."""
    if routing in _MAIN_STUB_2103:
        return _MAIN_STUB_2103[routing][0]
    h = _H2103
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
    if len(stub) > 0xAC:
        raise ValueError("2103 slash stub does not fit the .xdata spare")
    _MAIN_STUB_2103[routing] = (stub, h["STUB_ADDRESS"] + a.labels["cont"])
    return stub


def _make_local_scan_2103(cont_address):
    """Scan the local-command table for 2103 (same code as 2001)."""
    a = _Asm(_H2103["LOCAL_SCAN_ADDRESS"])
    a.emit("803e2e")                   # cmp byte [rsi], '.'
    a.jcc8("74", "first")              # je first
    a.emit("803e2f")                   # cmp byte [rsi], '/'
    a.jcc8("75", "nomatch")            # jne nomatch
    a.label("first")
    a.lea("r10", "table")              # lea r10, [rip+table]
    a.emit("41bb" + struct.pack("<I", _H2103["LOCAL_TABLE_ROWS"]).hex())  # mov r11d, rows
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
    return a.finish({"miss": _H2103["MISS_ROUTER_ADDRESS"],
                     "table": _H2103["LOCAL_TABLE_ADDRESS"],
                     "client_slot": _H2103["SLOT_CLIENT"]})


_MAIN_STUB_2103_LOCAL = _make_main_stub_2103(ROUTING_LOCAL)
_LOCAL_SCAN_2103 = _make_local_scan_2103(_MAIN_STUB_2103_LOCAL[1])


def _make_miss_router_2103():
    a = _Asm(_H2103["MISS_ROUTER_ADDRESS"])
    a.emit("ff25")
    a.fixups.append((len(a.code), 4, "cont_slot"))
    a.code.extend(b"\x00" * 4)          # jmp qword [rip+cont_slot]
    return a.finish({"cont_slot": _H2103["SLOT_CONT"]})


def _make_send_replay_2103():
    """Replay the plain-chat send instruction (field 0xC969 on 2103)."""
    a = _Asm(_H2103["SEND_REPLAY_ADDRESS"])
    a.emit("488b3d")
    a.fixups.append((len(a.code), 4, "client_slot"))
    a.code.extend(b"\x00" * 4)          # mov rdi, [rip+client_slot]
    a.emit(_H2103["SEND_ORIGINAL"].hex())  # cmp byte [rdi+0xc969], 0
    a.jmp("resume")
    return a.finish({"client_slot": _H2103["SLOT_CLIENT"],
                     "resume": _H2103["SEND_RESUME"]})


def _make_send_stub_2103():
    """Claim local commands at the plain chat send site (not installed)."""
    a = _Asm(_H2103["SEND_STUB_ADDRESS"])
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
    return a.finish({"client_slot": _H2103["SLOT_CLIENT"], "site_slot": _H2103["SLOT_SITE"],
                     "cont_slot": _H2103["SLOT_CONT"],
                     "scan": _H2103["LOCAL_SCAN_ADDRESS"],
                     "replay": _H2103["SEND_REPLAY_ADDRESS"]})


def _make_send_hook_2103():
    return (b"\xe9" + struct.pack("<i", _H2103["SEND_STUB_ADDRESS"]
                                  - (_H2103["SEND_HOOK"] + 5))
            + b"\x90" * (len(_H2103["SEND_ORIGINAL"]) - 5))


def _make_route_stub_2103():
    """Widen the chat-submit first-byte test from '/' to '/' or '.' (2103)."""
    a = _Asm(_H2103["ROUTE_STUB_ADDRESS"])
    a.emit("418a06")                   # mov al, [r14]
    a.emit("24fe")                     # and al, 0xfe   ('/'=0x2f, '.'=0x2e)
    a.emit("3c2e")                     # cmp al, 0x2e
    a.jcc("85", "chat")                # jne chat
    a.jmp("command")
    stub = a.finish({"chat": _H2103["ROUTE_CHAT"],
                     "command": _H2103["ROUTE_COMMAND"]})
    if _H2103["ROUTE_STUB_ADDRESS"] + len(stub) > _H2103["HELPER_CAVES"][1][0]:
        raise ValueError("2103 chat-route stub overruns its .xdata slot")
    return stub


def _make_route_jump_2103():
    jump = relative(b"\xe9", _H2103["ROUTE_HOOK"], _H2103["ROUTE_STUB_ADDRESS"])
    return jump + b"\x90" * (len(_H2103["ROUTE_ORIGINAL"]) - len(jump))


def _make_decline_mark_stub_2103():
    """Set the decline marker when the local display path gets a dot line."""
    h = _H2103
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


def _make_decline_call_stub_2103():
    """Call the chain, then forward a declined dot line to the stock chat send."""
    h = _H2103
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


def _make_decline_mark_jump_2103():
    h = _H2103
    jump = relative(b"\xe9", h["DECLINE_MARK_HOOK"], h["DECLINE_MARK_STUB_ADDRESS"])
    return jump + b"\x90" * (len(h["DECLINE_MARK_ORIGINAL"]) - len(jump))


def _make_decline_call_jump_2103():
    return relative(b"\xe9", _H2103["DECLINE_CALL_HOOK"],
                    _H2103["DECLINE_CALL_STUB_ADDRESS"])


def _make_dispatch_stub_2103():
    """Make the dispatcher decline dot lines (2103)."""
    a = _Asm(_H2103["DISPATCH_STUB_ADDRESS"])
    a.emit("803a2e")                  # cmp byte [rdx], '.'
    a.jcc8("75", "real")              # jne real
    a.emit("31c0")                   # xor eax, eax
    a.emit("c3")                     # ret
    a.label("real")
    a.emit("4157")                   # push r15
    a.emit("4156")                   # push r14
    a.emit("4155")                   # push r13
    a.jmp("replay")
    return a.finish({"replay": _H2103["DISPATCH_REPLAY"]})


def _make_dispatch_jump_2103():
    h = _H2103
    jump = relative(b"\xe9", h["DISPATCH_HOOK"], h["DISPATCH_STUB_ADDRESS"])
    return jump + b"\x90" * (len(h["DISPATCH_ORIGINAL"]) - len(jump))


def _make_shared_router_2103():
    """Handler return: chain -> chat epilogue, send site -> send cleanup."""
    a = _Asm(_H2103["SHARED_ROUTER_ADDRESS"])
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
    return a.finish({"site_slot": _H2103["SLOT_SITE"],
                     "chat_epilogue": _H2103["EPILOGUE"],
                     "send_cleanup": _H2103["SEND_CLEANUP"]})


def _make_trampoline_2103():
    """Divert `.hub` and `.edit` to the shared arm guard."""
    a = _Asm(_H2103["TRAMPOLINE_ADDRESS"])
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
    return a.finish({"restore_resume": _h2103_at("resume"),
                     "hub_guard": _h2103_at("hub_guard"),
                     "hub_arm_guard": _h2103_at("hub_arm_guard")})


def _make_clear_stub_2103():
    """`/clearchat` passes through; `/cc` and `/cls` call the stock dispatcher."""
    h = _H2103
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
    return a.finish({"restore_resume": _h2103_at("resume"), "epilogue": h["EPILOGUE"],
                     "clearchat": h["CLEARCHAT_STR"]})


def _make_we_stub_2103():
    """`//set`, `//undo`, `//pos1`, `//pos2` (already shifted to one slash)."""
    h = _H2103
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


def _make_router_2103(routing=ROUTING_LOCAL):
    """`/replace`, `/copy`, `/paste` (shifted from `//...`) go to the dot path."""
    h = _H2103
    a = _Asm(h["REPLACE_STUB_ADDRESS"])
    a.emit("4889c6")                   # mov rsi, rax   (replayed original)
    a.emit("4889d7")                   # mov rdi, rdx
    if routing == ROUTING_SERVER:
        a.jmp("resume")
        return a.finish({"resume": h["REPLACE_RESUME"]})
    if routing != ROUTING_LOCAL:
        raise ValueError(f"unknown WorldEdit routing: {routing!r}")
    a.emit("4883ff05")                 # cmp rdi, 5
    a.jcc8("72", "resume")             # jb resume
    a.emit("8b06")                     # mov eax, [rsi]
    a.emit("0d20202020")               # or
    a.emit("3d2f636f70")               # cmp eax, '/cop'
    a.jcc8("74", "copy")               # je
    a.emit("3d2f706173")               # cmp eax, '/pas'
    a.jcc8("74", "paste")              # je
    a.emit("3d2f726570")               # cmp eax, '/rep'
    a.jcc8("75", "resume")             # jne
    a.emit("4883ff08")                 # cmp rdi, 8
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
    a.emit("4883ff06")                 # cmp rdi, 6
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


def _make_spawn_stub_2103():
    """Teleport to the stored spawn point (2103 field subset).

    Only the fields whose 2103 offsets are proved are reset; the extra
    2001-state zeroing is left unported (documented in commands-anchors.md).
    """
    h = _H2103
    a = _Asm(h["SPAWN_STUB_ADDRESS"])
    a.emit("f20f1083" + struct.pack("<I", h["SPAWN"]).hex())       # movsd xmm0, [rbx+SPAWN]
    a.emit("f30f108b" + struct.pack("<I", h["SPAWN_Z"]).hex())     # movss xmm1, [rbx+SPAWN_Z]
    a.emit("0f1383" + struct.pack("<I", h["POSITION"]).hex())      # movlps [rbx+POSITION], xmm0
    a.emit("f30f118b" + struct.pack("<I", h["POSITION"] + 8).hex())  # movss [rbx+POS+8], xmm1
    a.emit("0f1383" + struct.pack("<I", h["PREVIOUS"]).hex())      # movlps [rbx+PREV], xmm0
    a.emit("f30f118b" + struct.pack("<I", h["PREVIOUS"] + 8).hex())  # movss [rbx+PREV+8], xmm1
    a.emit("0f57d2")                   # xorps xmm2, xmm2
    a.emit("48c783" + struct.pack("<I", h["VELOCITY"]).hex() + "00000000")   # mov qword [vel],0
    a.emit("c783" + struct.pack("<I", h["VELOCITY"] + 8).hex() + "00000000")  # mov dword [vel+8],0
    a.emit(_spawn_facing(h))   # the /hub facing: yaw +pi/2, pitch 0 (2026-12-30)
    a.emit("4889d9")                   # mov rcx, rbx
    a.lea("rdx", "msg_spawn")
    a.emit("41b8" + struct.pack("<I", len(_H2103_MSG["msg_spawn"])).hex())
    a.call(h["PRINTER"])
    a.jmp("epilogue")
    return a.finish({"msg_spawn": _H2103["HELPER_DATA_ADDRESS"] + _H2103_DATA["msg_spawn"],
                     "epilogue": h["EPILOGUE"]})


def _make_gold_jump_2103():
    """The .idata gold slot: jump to the real gold code in the helper."""
    at = _H2103["SPAWN_STUB_ADDRESS"] + len(_make_spawn_stub_2103())
    return b"\xe9" + struct.pack("<i", _h2103_at("gold") - (at + 5))


def _make_hook_jump_2103():
    h = _H2103
    return b"\xe9" + struct.pack("<i", h["STUB_ADDRESS"] - (h["HOOK"] + 5))


def _make_replace_jump_2103():
    h = _H2103
    jump = b"\xe9" + struct.pack("<i", h["REPLACE_STUB_ADDRESS"] - (h["REPLACE_HOOK"] + 5))
    return jump + b"\x90" * (len(h["REPLACE_ORIGINAL"]) - len(jump))


def _make_tick_jump_2103():
    h = _H2103
    at = h["TICK_HOOK"]
    jump = b"\xe9" + struct.pack("<i", _h2103_at("tick") - (at + 5))
    return jump + b"\x90" * (len(h["TICK_ORIGINAL"]) - len(jump))


_MISS_ROUTER_2103 = _make_miss_router_2103()
_SEND_REPLAY_2103 = _make_send_replay_2103()
_SEND_STUB_2103 = _make_send_stub_2103()
_ROUTE_STUB_2103 = _make_route_stub_2103()
_DECLINE_MARK_STUB_2103 = _make_decline_mark_stub_2103()
_DECLINE_CALL_STUB_2103 = _make_decline_call_stub_2103()
_DISPATCH_STUB_2103 = _make_dispatch_stub_2103()
_SHARED_ROUTER_2103 = _make_shared_router_2103()


_2301_SHA256 = "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9"

_H2301 = {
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
    # The 2301 helper code (0x3AD) is larger than any single free run next to
    # the other chain stubs, so it is assembled as one logical stream and
    # placed across these zero runs.  Every internal reference is rel32 and
    # recomputed against the physical addresses.
    #
    # Only runs whose *file* bytes are zero (or that lie past the file end)
    # can be used: pbmod.apply_mods checks every patch against the source file,
    # and a VA in a mapped zero tail is addressed by its would-be file offset,
    # which for .text/.pdata/.idata-beyond-0x312 lands in another section's raw
    # data.  Measured capacities (see .opencode-findings/2301/slash-prefix.md):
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
    # The client struct grew: every field below is proved at its own 2301
    # instruction (see .opencode-findings/2301/slash-prefix.md), never by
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
_H2301_DATA = _H2001_DATA
_H2301_CODE = _H2001_CODE
_H2301_MSG = _H2001_MSG


def _build_helper_2301(spawn=DEFAULT_HALL_SPAWN):
    """The 2301 helper, split over three caves (see ``_H2301`` cave slots).

    Returns ``(pieces, offsets)``: ``pieces`` is ``[(VA, bytes)]`` and
    ``offsets`` maps every internal label to its physical address.  The logical
    code is emitted as one stream, then placed in .reloc tail, .idata spare and
    .xdata spare; rel32 fields are recomputed across the segment boundaries.
    """
    values = tuple(float(v) for v in spawn)
    if len(values) != 3 or not all(math.isfinite(v) for v in values):
        raise ValueError("invalid Hall spawn point")
    h = _H2301
    a = _Asm(0)                            # logical stream, physical later
    absolute = {name: h["HELPER_DATA_ADDRESS"] + offset
                for name, offset in _H2301_DATA.items()}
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
    a.emit("41b8" + struct.pack("<I", len(_H2301_MSG["msg_gold"])).hex())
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
    a.emit("41b8" + struct.pack("<I", len(_H2301_MSG["msg_fly"])).hex())
    a.jmp("fly_print")
    a.label("fly_land")
    a.lea("rdx", "msg_land")
    a.emit("41b8" + struct.pack("<I", len(_H2301_MSG["msg_land"])).hex())
    a.jmp("fly_print")
    a.label("fly_nocap")
    a.lea("rdx", "msg_nocap")
    a.emit("41b8" + struct.pack("<I", len(_H2301_MSG["msg_nocap"])).hex())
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
        raise ValueError(f"2301 helper code 0x{len(a.code):x} does not fit the "
                         f"available zero caves (placed 0x{placed:x})")
    pieces = a.place(segments, absolute)
    offsets = {name: a.physical(name) for name in a.labels}
    return pieces, offsets


_HELPER_2301_PIECES, _HELPER_2301_OFFSETS = _build_helper_2301()
#: The helper's mutable data block (Hall spawn, pending snap, Hub flag, messages)
#: lives in the .rdata padding after the local-command table.
_HELPER_2301_DATA_BLOCK = bytearray(_H2301_CODE)
struct.pack_into("<3f", _HELPER_2301_DATA_BLOCK, _H2301_DATA["hall_spawn"], *DEFAULT_HALL_SPAWN)
for _name, _payload in _H2301_MSG.items():
    _at = _H2301_DATA[_name]
    _HELPER_2301_DATA_BLOCK[_at:_at + len(_payload)] = _payload


def _h2301_at(name):
    return _HELPER_2301_OFFSETS[name]


def _make_helper_2301(spawn=DEFAULT_HALL_SPAWN):
    """The helper patches ``[(VA, bytes)]`` for the 2301 layout."""
    pieces, _offsets = _build_helper_2301(spawn)
    data = bytearray(_HELPER_2301_DATA_BLOCK)
    struct.pack_into("<3f", data, _H2301_DATA["hall_spawn"], *spawn)
    return pieces + [(_H2301["HELPER_DATA_ADDRESS"], bytes(data))]


_MAIN_STUB_2301 = {}


def _make_main_stub_2301(routing=ROUTING_LOCAL):
    """Thin chat-submit stub for 2301 (same shape as the 2001 one)."""
    if routing in _MAIN_STUB_2301:
        return _MAIN_STUB_2301[routing][0]
    h = _H2301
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
        raise ValueError("2301 slash stub does not fit the .xdata spare")
    _MAIN_STUB_2301[routing] = (stub, h["STUB_ADDRESS"] + a.labels["cont"])
    return stub


def _make_local_scan_2301(cont_address):
    """Scan the local-command table for 2301 (same code as 2001)."""
    a = _Asm(_H2301["LOCAL_SCAN_ADDRESS"])
    a.emit("803e2e")                   # cmp byte [rsi], '.'
    a.jcc8("74", "first")              # je first
    a.emit("803e2f")                   # cmp byte [rsi], '/'
    a.jcc8("75", "nomatch")            # jne nomatch
    a.label("first")
    a.lea("r10", "table")              # lea r10, [rip+table]
    a.emit("41bb" + struct.pack("<I", _H2301["LOCAL_TABLE_ROWS"]).hex())  # mov r11d, rows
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
    return a.finish({"miss": _H2301["MISS_ROUTER_ADDRESS"],
                     "table": _H2301["LOCAL_TABLE_ADDRESS"],
                     "client_slot": _H2301["SLOT_CLIENT"]})


_MAIN_STUB_2301_LOCAL = _make_main_stub_2301(ROUTING_LOCAL)
_LOCAL_SCAN_2301 = _make_local_scan_2301(_MAIN_STUB_2301_LOCAL[1])


def _make_miss_router_2301():
    a = _Asm(_H2301["MISS_ROUTER_ADDRESS"])
    a.emit("ff25")
    a.fixups.append((len(a.code), 4, "cont_slot"))
    a.code.extend(b"\x00" * 4)          # jmp qword [rip+cont_slot]
    return a.finish({"cont_slot": _H2301["SLOT_CONT"]})


def _make_send_replay_2301():
    """Replay the plain-chat send instruction (field 0xC969 on 2301)."""
    a = _Asm(_H2301["SEND_REPLAY_ADDRESS"])
    a.emit("488b3d")
    a.fixups.append((len(a.code), 4, "client_slot"))
    a.code.extend(b"\x00" * 4)          # mov rdi, [rip+client_slot]
    a.emit(_H2301["SEND_ORIGINAL"].hex())  # cmp byte [rdi+0xc969], 0
    a.jmp("resume")
    return a.finish({"client_slot": _H2301["SLOT_CLIENT"],
                     "resume": _H2301["SEND_RESUME"]})


def _make_send_stub_2301():
    """Claim local commands at the plain chat send site (not installed)."""
    a = _Asm(_H2301["SEND_STUB_ADDRESS"])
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
    return a.finish({"client_slot": _H2301["SLOT_CLIENT"], "site_slot": _H2301["SLOT_SITE"],
                     "cont_slot": _H2301["SLOT_CONT"],
                     "scan": _H2301["LOCAL_SCAN_ADDRESS"],
                     "replay": _H2301["SEND_REPLAY_ADDRESS"]})


def _make_send_hook_2301():
    return (b"\xe9" + struct.pack("<i", _H2301["SEND_STUB_ADDRESS"]
                                  - (_H2301["SEND_HOOK"] + 5))
            + b"\x90" * (len(_H2301["SEND_ORIGINAL"]) - 5))


def _make_route_stub_2301():
    """Widen the chat-submit first-byte test from '/' to '/' or '.' (2301)."""
    a = _Asm(_H2301["ROUTE_STUB_ADDRESS"])
    a.emit("418a06")                   # mov al, [r14]
    a.emit("24fe")                     # and al, 0xfe   ('/'=0x2f, '.'=0x2e)
    a.emit("3c2e")                     # cmp al, 0x2e
    a.jcc("85", "chat")                # jne chat
    a.jmp("command")
    stub = a.finish({"chat": _H2301["ROUTE_CHAT"],
                     "command": _H2301["ROUTE_COMMAND"]})
    if _H2301["ROUTE_STUB_ADDRESS"] + len(stub) > _H2301["STUB_ADDRESS"] + 0xAC:
        raise ValueError("2301 chat-route stub overruns its .xdata slot")
    return stub


def _make_route_jump_2301():
    jump = relative(b"\xe9", _H2301["ROUTE_HOOK"], _H2301["ROUTE_STUB_ADDRESS"])
    return jump + b"\x90" * (len(_H2301["ROUTE_ORIGINAL"]) - len(jump))


def _make_decline_mark_stub_2301():
    """Set the decline marker when the local display path gets a dot line."""
    h = _H2301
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


def _make_decline_call_stub_2301():
    """Call the chain, then forward a declined dot line to the stock chat send."""
    h = _H2301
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


def _make_decline_mark_jump_2301():
    h = _H2301
    jump = relative(b"\xe9", h["DECLINE_MARK_HOOK"], h["DECLINE_MARK_STUB_ADDRESS"])
    return jump + b"\x90" * (len(h["DECLINE_MARK_ORIGINAL"]) - len(jump))


def _make_decline_call_jump_2301():
    return relative(b"\xe9", _H2301["DECLINE_CALL_HOOK"],
                    _H2301["DECLINE_CALL_STUB_ADDRESS"])


def _make_dispatch_stub_2301():
    """Make the dispatcher decline dot lines (2301)."""
    a = _Asm(_H2301["DISPATCH_STUB_ADDRESS"])
    a.emit("803a2e")                  # cmp byte [rdx], '.'
    a.jcc8("75", "real")              # jne real
    a.emit("31c0")                   # xor eax, eax
    a.emit("c3")                     # ret
    a.label("real")
    a.emit("4157")                   # push r15
    a.emit("4156")                   # push r14
    a.emit("4155")                   # push r13
    a.jmp("replay")
    return a.finish({"replay": _H2301["DISPATCH_REPLAY"]})


def _make_dispatch_jump_2301():
    h = _H2301
    jump = relative(b"\xe9", h["DISPATCH_HOOK"], h["DISPATCH_STUB_ADDRESS"])
    return jump + b"\x90" * (len(h["DISPATCH_ORIGINAL"]) - len(jump))


def _make_shared_router_2301():
    """Handler return: chain -> chat epilogue, send site -> send cleanup."""
    a = _Asm(_H2301["SHARED_ROUTER_ADDRESS"])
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
    return a.finish({"site_slot": _H2301["SLOT_SITE"],
                     "chat_epilogue": _H2301["EPILOGUE"],
                     "send_cleanup": _H2301["SEND_CLEANUP"]})


def _make_trampoline_2301():
    """Divert `.hub` and `.edit` to the shared arm guard."""
    a = _Asm(_H2301["TRAMPOLINE_ADDRESS"])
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
    return a.finish({"restore_resume": _h2301_at("resume"),
                     "hub_guard": _h2301_at("hub_guard"),
                     "hub_arm_guard": _h2301_at("hub_arm_guard")})


def _make_clear_stub_2301():
    """`/clearchat` passes through; `/cc` and `/cls` call the stock dispatcher."""
    h = _H2301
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
    return a.finish({"restore_resume": _h2301_at("resume"), "epilogue": h["EPILOGUE"],
                     "clearchat": h["CLEARCHAT_STR"]})


def _make_we_stub_2301():
    """`//set`, `//undo`, `//pos1`, `//pos2` (already shifted to one slash)."""
    h = _H2301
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


def _make_router_2301(routing=ROUTING_LOCAL):
    """`/replace`, `/copy`, `/paste` (shifted from `//...`) go to the dot path."""
    h = _H2301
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


def _make_spawn_stub_2301():
    """Teleport to the stored spawn point with the /hub facing (2301 field subset).

    Only the fields whose 2301 offsets are proved are reset; the extra
    2001-state zeroing is left unported (documented in commands-anchors.md).
    The /hub facing (yaw +pi/2, pitch 0) is the user's "make /spawn actually rotate
    the same way as our /hub does" (2026-12-30). The stub is written to fit the
    .idata run it shares with the /gold jump (0x65 bytes to the next helper piece):
    the position copy goes through rax/ecx, the velocity and the pitch through one
    zeroed eax - 0x5E bytes where the old stub without the facing was 0x60.
    """
    h = _H2301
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
    a.emit("41b8" + struct.pack("<I", len(_H2301_MSG["msg_spawn"])).hex())
    a.call(h["PRINTER"])
    a.jmp("epilogue")
    return a.finish({"msg_spawn": _H2301["HELPER_DATA_ADDRESS"] + _H2301_DATA["msg_spawn"],
                     "epilogue": h["EPILOGUE"]})


def _make_gold_jump_2301():
    """The .idata gold slot: jump to the real gold code in the helper."""
    at = _H2301["SPAWN_STUB_ADDRESS"] + len(_make_spawn_stub_2301())
    return b"\xe9" + struct.pack("<i", _h2301_at("gold") - (at + 5))


def _make_hook_jump_2301():
    h = _H2301
    return b"\xe9" + struct.pack("<i", h["STUB_ADDRESS"] - (h["HOOK"] + 5))


def _make_replace_jump_2301():
    h = _H2301
    jump = b"\xe9" + struct.pack("<i", h["REPLACE_STUB_ADDRESS"] - (h["REPLACE_HOOK"] + 5))
    return jump + b"\x90" * (len(h["REPLACE_ORIGINAL"]) - len(jump))


def _make_tick_jump_2301():
    h = _H2301
    at = h["TICK_HOOK"]
    jump = b"\xe9" + struct.pack("<i", _h2301_at("tick") - (at + 5))
    return jump + b"\x90" * (len(h["TICK_ORIGINAL"]) - len(jump))


_MISS_ROUTER_2301 = _make_miss_router_2301()
_SEND_REPLAY_2301 = _make_send_replay_2301()
_SEND_STUB_2301 = _make_send_stub_2301()
_ROUTE_STUB_2301 = _make_route_stub_2301()
_DECLINE_MARK_STUB_2301 = _make_decline_mark_stub_2301()
_DECLINE_CALL_STUB_2301 = _make_decline_call_stub_2301()
_DISPATCH_STUB_2301 = _make_dispatch_stub_2301()
_SHARED_ROUTER_2301 = _make_shared_router_2301()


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
    # The chat-submit frame grew: the trimmed text String is at [rsp+0x1a0]
    # (2301: +0x190; `lea rax,[rsp+0x1a0]` at 0x14008A466) with its length
    # at +0x1a8, and the displaced store is [rsp+0x420] (2301: +0x3c0).
    "DECLINE_TEXT_SLOT": 0x1A0,
    "DECLINE_LEN_SLOT": 0x1A8,
    # In the 2801 routing function the text pointer travels in r12 and its
    # length in rbx (2301: r14 / r15; `mov rdx,r12; mov r8,rbx` before the
    # call at 0x14005A978, `mov rdx,rbx` at the send 0x14005ABE1).
    "DECLINE_LEN_REGISTER": "rbx",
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
    a.emit("418a0424")                 # mov al, [r12]   (2801 text pointer; 2301 used r14)
    a.emit("24fe")                     # and al, 0xfe   ('/'=0x2f, '.'=0x2e)
    a.emit("3c2e")                     # cmp al, 0x2e
    a.jcc("85", "chat")                # jne chat
    a.jmp("command")
    stub = a.finish({"chat": _H2801["ROUTE_CHAT"],
                     "command": _H2801["ROUTE_COMMAND"]})
    # 0x13 bytes: 2301's `mov al,[r14]` was 3 bytes, `mov al,[r12]` is 4.
    # The helper stream's .xdata run starts at +0xAD (HELPER_CAVES[1]).
    if _H2801["ROUTE_STUB_ADDRESS"] + len(stub) > _H2801["STUB_ADDRESS"] + 0xAD:
        raise ValueError("2801 chat-route stub overruns its .xdata slot")
    return stub


def _make_route_jump_2801():
    jump = relative(b"\xe9", _H2801["ROUTE_HOOK"], _H2801["ROUTE_STUB_ADDRESS"])
    return jump + b"\x90" * (len(_H2801["ROUTE_ORIGINAL"]) - len(jump))


def _make_decline_mark_stub_2801():
    """Mark a dot line for forwarding and skip the stock local echo.

    2801 moved the chat-submit frame: the trimmed text String is at
    ``[rsp+0x1a0]`` (+0x1a8 its length) and the displaced store writes
    ``[rsp+0x420]`` - the 2301 builder still reads ``+0x190``/``+0x198`` and
    replays a ``+0x3c0`` store, which on 2801 neither sets the flag nor
    performs the displaced instruction, so every dot line was dropped.

    The hook sits inside the stock local-display path of the chat chain:
    after the dispatcher declines a line whose first byte is not '/', the
    code at 0x14008A476..0x14008A4B7 formats it as ``\\t<Player> <text>``
    (`0x142e96a6e`) and prints it through the chat printer 0x1403C5F60 - the
    ``<player> .xyz`` line.  The 2301 build has the same stock code and the
    same stub (it only saves the length), so this echo is not a 2801-only
    defect of the stub; the 2801 stub now records the length for the
    decline-call stub and jumps to the function epilogue instead, so the
    local echo prints nothing and the server's answer is the only line.  The
    stock local-display block is reached only for text whose first byte is
    not '/'; with our dispatcher-decline stub returning 0 only for lines
    starting with '.', every line the client sends here starts with '.'
    (a non-dot line, which the client never routes here, is not flagged and
    is not printed either).  The 2301 table is unchanged.
    """
    h = _H2801
    text = h["DECLINE_TEXT_SLOT"]
    length = h["DECLINE_LEN_SLOT"]
    # Displacements are little-endian in the instruction: encode, do not
    # print the number (0x1a0 is `a0 01 00 00`, not `00 00 01 a0`).
    text_disp = struct.pack("<I", text).hex()
    len_disp = struct.pack("<I", length).hex()
    a = _Asm(h["DECLINE_MARK_STUB_ADDRESS"])
    a.emit("488b8424" + text_disp)     # mov rax, [rsp+0x1a0]  text
    a.emit("80382e")                  # cmp byte [rax], '.'
    a.jcc8("75", "silent")            # jne silent
    a.emit("c605")                    # mov byte [rip+flag], 1
    disp = h["DECLINE_FLAG_ADDRESS"] - (h["DECLINE_MARK_STUB_ADDRESS"] + len(a.code) + 5)
    a.code.extend(struct.pack("<i", disp) + b"\x01")
    a.emit("8b8424" + len_disp)       # mov eax, [rsp+0x1a8]  length (zero-extended)
    a.emit("8905")
    a.fixups.append((len(a.code), 4, "len"))
    a.code.extend(b"\x00" * 4)         # mov [rip+len], eax
    a.label("silent")
    a.jmp("epilogue")                  # skip the stock format + local echo
    return a.finish({"epilogue": h["EPILOGUE"],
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
    # The stock send reads the length from rbx on 2801 (2301: r15):
    # `mov rbx,[rip+len]` is 48 8b 1d, `mov r15,[rip+len]` is 4c 8b 3d.
    a.emit("488b1d" if h.get("DECLINE_LEN_REGISTER", "r15") == "rbx" else "4c8b3d")
    a.fixups.append((len(a.code), 4, "len"))
    a.code.extend(b"\x00" * 4)         # mov rbx/r15, [len]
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



BUILDS = {
    "2001": {
      "slash-prefix": {
        "SOURCE_SHA256": _2001_SHA256,
        "IMAGE_BASE": 0x140000000,
        "HOOK": _H2001["HOOK"],
        "ORIGINAL": _H2001["ORIGINAL"],
        "STUB_ADDRESS": _H2001["STUB_ADDRESS"],
        "SPAWN_STUB_ADDRESS": _H2001["SPAWN_STUB_ADDRESS"],
        "GOLD_STUB_ADDRESS": _H2001["SPAWN_STUB_ADDRESS"] + len(_make_spawn_stub_2001()),
        "WE_STUB_ADDRESS": _H2001["WE_STUB_ADDRESS"],
        "HELPER_ADDRESS": _H2001["HELPER_ADDRESS"],
        "HELPER_SIZE": len(_HELPER_2001),
        "CLEAR_STUB_ADDRESS": _H2001["CLEAR_STUB_ADDRESS"],
        "REPLACE_HOOK": _H2001["REPLACE_HOOK"],
        "REPLACE_ORIGINAL": _H2001["REPLACE_ORIGINAL"],
        "REPLACE_STUB_ADDRESS": _H2001["REPLACE_STUB_ADDRESS"],
        "TRAMPOLINE_ADDRESS": _H2001["TRAMPOLINE_ADDRESS"],
        "TRAMPOLINE": _make_trampoline_2001(),
        "LOCAL_SCAN_ADDRESS": LOCAL_SCAN_ADDRESS,
        "LOCAL_SCAN": _LOCAL_SCAN_2001,
        "LOCAL_TABLE_ADDRESS": LOCAL_TABLE_ADDRESS,
        "LOCAL_ROW_SIZE": LOCAL_ROW_SIZE,
        "LOCAL_TABLE_ROWS": LOCAL_TABLE_ROWS,
        "MISS_ROUTER_ADDRESS": MISS_ROUTER_ADDRESS,
        "MISS_ROUTER": _MISS_ROUTER_2001,
        "SEND_REPLAY_ADDRESS": SEND_REPLAY_ADDRESS,
        "SEND_REPLAY": _SEND_REPLAY_2001,
        "SEND_HOOK": SEND_HOOK,
        "SEND_ORIGINAL": SEND_ORIGINAL,
        "SEND_STUB_ADDRESS": SEND_STUB_ADDRESS,
        "SEND_STUB": _SEND_STUB_2001,
        "SEND_HOOK_JUMP": _make_send_hook_2001(),
        "SLOT_CLIENT": SLOT_CLIENT,
        "SLOT_SITE": SLOT_SITE,
        "SLOT_CONT": SLOT_CONT,
        "SEND_CLEANUP": SEND_CLEANUP,
        "SHARED_ROUTER_ADDRESS": SHARED_ROUTER_ADDRESS,
        "SHARED_ROUTER": _SHARED_ROUTER_2001,
        "ROUTE_HOOK": ROUTE_HOOK,
        "ROUTE_ORIGINAL": ROUTE_ORIGINAL,
        "ROUTE_STUB_ADDRESS": ROUTE_STUB_ADDRESS,
        "ROUTE_STUB": _ROUTE_STUB_2001,
        "ROUTE_HOOK_JUMP": _make_route_jump_2001(),
        "DECLINE_MARK_HOOK": DECLINE_MARK_HOOK,
        "DECLINE_MARK_ORIGINAL": DECLINE_MARK_ORIGINAL,
        "DECLINE_MARK_STUB_ADDRESS": DECLINE_MARK_STUB_ADDRESS,
        "DECLINE_MARK_STUB": _DECLINE_MARK_STUB_2001,
        "DECLINE_MARK_JUMP": _make_decline_mark_jump_2001(),
        "DECLINE_CALL_HOOK": DECLINE_CALL_HOOK,
        "DECLINE_CALL_ORIGINAL": DECLINE_CALL_ORIGINAL,
        "DECLINE_CALL_STUB_ADDRESS": DECLINE_CALL_STUB_ADDRESS,
        "DECLINE_CALL_STUB": _DECLINE_CALL_STUB_2001,
        "DECLINE_CALL_JUMP": _make_decline_call_jump_2001(),
        "DISPATCH_HOOK": DISPATCH_HOOK,
        "DISPATCH_ORIGINAL": DISPATCH_ORIGINAL,
        "DISPATCH_STUB_ADDRESS": DISPATCH_STUB_ADDRESS,
        "DISPATCH_STUB": _DISPATCH_STUB_2001,
        "DISPATCH_JUMP": _make_dispatch_jump_2001(),
        "TICK_HOOK": _H2001["TICK_HOOK"],
        "TICK_ORIGINAL": _H2001["TICK_ORIGINAL"],
        "CLEARCHAT_STR": _H2001["CLEARCHAT_STR"],
        "make_stub": _make_main_stub_2001,
        "make_spawn_stub": _make_spawn_stub_2001,
        "make_gold_stub": _make_gold_jump_2001,
        "make_clear_stub": _make_clear_stub_2001,
        "make_we_stub": _make_we_stub_2001,
        "make_replace_stub": _make_router_2001,
        "make_helper": _make_helper_2001,
        "make_hook_jump": _make_hook_jump_2001,
        "make_replace_jump": _make_replace_jump_2001,
        "make_tick_jump": _make_tick_jump_2001,
      },
    },
    "2103": {
      "slash-prefix": {
        "SOURCE_SHA256": _2103_SHA256,
        "IMAGE_BASE": 0x140000000,
        "HOOK": _H2103["HOOK"],
        "ORIGINAL": _H2103["ORIGINAL"],
        "STUB_ADDRESS": _H2103["STUB_ADDRESS"],
        "SPAWN_STUB_ADDRESS": _H2103["SPAWN_STUB_ADDRESS"],
        "GOLD_STUB_ADDRESS": _H2103["SPAWN_STUB_ADDRESS"] + len(_make_spawn_stub_2103()),
        "WE_STUB_ADDRESS": _H2103["WE_STUB_ADDRESS"],
        "HELPER_ADDRESS": _H2103["HELPER_CAVES"][0][0],
        "HELPER_SIZE": sum(len(piece) for _va, piece in _HELPER_2103_PIECES)
                       + len(_HELPER_2103_DATA_BLOCK),
        "CLEAR_STUB_ADDRESS": _H2103["CLEAR_STUB_ADDRESS"],
        "REPLACE_HOOK": _H2103["REPLACE_HOOK"],
        "REPLACE_ORIGINAL": _H2103["REPLACE_ORIGINAL"],
        "REPLACE_STUB_ADDRESS": _H2103["REPLACE_STUB_ADDRESS"],
        "TRAMPOLINE_ADDRESS": _H2103["TRAMPOLINE_ADDRESS"],
        "TRAMPOLINE": _make_trampoline_2103(),
        "LOCAL_SCAN_ADDRESS": _H2103["LOCAL_SCAN_ADDRESS"],
        "LOCAL_SCAN": _LOCAL_SCAN_2103,
        "LOCAL_TABLE_ADDRESS": _H2103["LOCAL_TABLE_ADDRESS"],
        "LOCAL_ROW_SIZE": _H2103["LOCAL_ROW_SIZE"],
        "LOCAL_TABLE_ROWS": _H2103["LOCAL_TABLE_ROWS"],
        "MISS_ROUTER_ADDRESS": _H2103["MISS_ROUTER_ADDRESS"],
        "MISS_ROUTER": _MISS_ROUTER_2103,
        "SEND_REPLAY_ADDRESS": _H2103["SEND_REPLAY_ADDRESS"],
        "SEND_REPLAY": _SEND_REPLAY_2103,
        "SEND_HOOK": _H2103["SEND_HOOK"],
        "SEND_ORIGINAL": _H2103["SEND_ORIGINAL"],
        "SEND_STUB_ADDRESS": _H2103["SEND_STUB_ADDRESS"],
        "SEND_STUB": _SEND_STUB_2103,
        "SEND_HOOK_JUMP": _make_send_hook_2103(),
        "SLOT_CLIENT": _H2103["SLOT_CLIENT"],
        "SLOT_SITE": _H2103["SLOT_SITE"],
        "SLOT_CONT": _H2103["SLOT_CONT"],
        "SEND_CLEANUP": _H2103["SEND_CLEANUP"],
        "SHARED_ROUTER_ADDRESS": _H2103["SHARED_ROUTER_ADDRESS"],
        "SHARED_ROUTER": _SHARED_ROUTER_2103,
        "ROUTE_HOOK": _H2103["ROUTE_HOOK"],
        "ROUTE_ORIGINAL": _H2103["ROUTE_ORIGINAL"],
        "ROUTE_STUB_ADDRESS": _H2103["ROUTE_STUB_ADDRESS"],
        "ROUTE_STUB": _ROUTE_STUB_2103,
        "ROUTE_HOOK_JUMP": _make_route_jump_2103(),
        "DECLINE_MARK_HOOK": _H2103["DECLINE_MARK_HOOK"],
        "DECLINE_MARK_ORIGINAL": _H2103["DECLINE_MARK_ORIGINAL"],
        "DECLINE_MARK_STUB_ADDRESS": _H2103["DECLINE_MARK_STUB_ADDRESS"],
        "DECLINE_MARK_STUB": _DECLINE_MARK_STUB_2103,
        "DECLINE_MARK_JUMP": _make_decline_mark_jump_2103(),
        "DECLINE_CALL_HOOK": _H2103["DECLINE_CALL_HOOK"],
        "DECLINE_CALL_ORIGINAL": _H2103["DECLINE_CALL_ORIGINAL"],
        "DECLINE_CALL_STUB_ADDRESS": _H2103["DECLINE_CALL_STUB_ADDRESS"],
        "DECLINE_CALL_STUB": _DECLINE_CALL_STUB_2103,
        "DECLINE_CALL_JUMP": _make_decline_call_jump_2103(),
        "DISPATCH_HOOK": _H2103["DISPATCH_HOOK"],
        "DISPATCH_ORIGINAL": _H2103["DISPATCH_ORIGINAL"],
        "DISPATCH_STUB_ADDRESS": _H2103["DISPATCH_STUB_ADDRESS"],
        "DISPATCH_STUB": _DISPATCH_STUB_2103,
        "DISPATCH_JUMP": _make_dispatch_jump_2103(),
        "TICK_HOOK": _H2103["TICK_HOOK"],
        "TICK_ORIGINAL": _H2103["TICK_ORIGINAL"],
        "CLEARCHAT_STR": _H2103["CLEARCHAT_STR"],
        "make_stub": _make_main_stub_2103,
        "make_spawn_stub": _make_spawn_stub_2103,
        "make_gold_stub": _make_gold_jump_2103,
        "make_clear_stub": _make_clear_stub_2103,
        "make_we_stub": _make_we_stub_2103,
        "make_replace_stub": _make_router_2103,
        "make_helper": _make_helper_2103,
        "make_hook_jump": _make_hook_jump_2103,
        "make_replace_jump": _make_replace_jump_2103,
        "make_tick_jump": _make_tick_jump_2103,
      },
    },
    "2301": {
      "slash-prefix": {
        "SOURCE_SHA256": _2301_SHA256,
        "IMAGE_BASE": 0x140000000,
        "HOOK": _H2301["HOOK"],
        "ORIGINAL": _H2301["ORIGINAL"],
        "STUB_ADDRESS": _H2301["STUB_ADDRESS"],
        "SPAWN_STUB_ADDRESS": _H2301["SPAWN_STUB_ADDRESS"],
        "GOLD_STUB_ADDRESS": _H2301["SPAWN_STUB_ADDRESS"] + len(_make_spawn_stub_2301()),
        "WE_STUB_ADDRESS": _H2301["WE_STUB_ADDRESS"],
        "HELPER_ADDRESS": _H2301["HELPER_CAVES"][0][0],
        "HELPER_SIZE": sum(len(piece) for _va, piece in _HELPER_2301_PIECES)
                       + len(_HELPER_2301_DATA_BLOCK),
        "CLEAR_STUB_ADDRESS": _H2301["CLEAR_STUB_ADDRESS"],
        "REPLACE_HOOK": _H2301["REPLACE_HOOK"],
        "REPLACE_ORIGINAL": _H2301["REPLACE_ORIGINAL"],
        "REPLACE_STUB_ADDRESS": _H2301["REPLACE_STUB_ADDRESS"],
        "TRAMPOLINE_ADDRESS": _H2301["TRAMPOLINE_ADDRESS"],
        "TRAMPOLINE": _make_trampoline_2301(),
        "LOCAL_SCAN_ADDRESS": _H2301["LOCAL_SCAN_ADDRESS"],
        "LOCAL_SCAN": _LOCAL_SCAN_2301,
        "LOCAL_TABLE_ADDRESS": _H2301["LOCAL_TABLE_ADDRESS"],
        "LOCAL_ROW_SIZE": _H2301["LOCAL_ROW_SIZE"],
        "LOCAL_TABLE_ROWS": _H2301["LOCAL_TABLE_ROWS"],
        "MISS_ROUTER_ADDRESS": _H2301["MISS_ROUTER_ADDRESS"],
        "MISS_ROUTER": _MISS_ROUTER_2301,
        "SEND_REPLAY_ADDRESS": _H2301["SEND_REPLAY_ADDRESS"],
        "SEND_REPLAY": _SEND_REPLAY_2301,
        "SEND_HOOK": _H2301["SEND_HOOK"],
        "SEND_ORIGINAL": _H2301["SEND_ORIGINAL"],
        "SEND_STUB_ADDRESS": _H2301["SEND_STUB_ADDRESS"],
        "SEND_STUB": _SEND_STUB_2301,
        "SEND_HOOK_JUMP": _make_send_hook_2301(),
        "SLOT_CLIENT": _H2301["SLOT_CLIENT"],
        "SLOT_SITE": _H2301["SLOT_SITE"],
        "SLOT_CONT": _H2301["SLOT_CONT"],
        "SEND_CLEANUP": _H2301["SEND_CLEANUP"],
        "SHARED_ROUTER_ADDRESS": _H2301["SHARED_ROUTER_ADDRESS"],
        "SHARED_ROUTER": _SHARED_ROUTER_2301,
        "ROUTE_HOOK": _H2301["ROUTE_HOOK"],
        "ROUTE_ORIGINAL": _H2301["ROUTE_ORIGINAL"],
        "ROUTE_STUB_ADDRESS": _H2301["ROUTE_STUB_ADDRESS"],
        "ROUTE_STUB": _ROUTE_STUB_2301,
        "ROUTE_HOOK_JUMP": _make_route_jump_2301(),
        "DECLINE_MARK_HOOK": _H2301["DECLINE_MARK_HOOK"],
        "DECLINE_MARK_ORIGINAL": _H2301["DECLINE_MARK_ORIGINAL"],
        "DECLINE_MARK_STUB_ADDRESS": _H2301["DECLINE_MARK_STUB_ADDRESS"],
        "DECLINE_MARK_STUB": _DECLINE_MARK_STUB_2301,
        "DECLINE_MARK_JUMP": _make_decline_mark_jump_2301(),
        "DECLINE_CALL_HOOK": _H2301["DECLINE_CALL_HOOK"],
        "DECLINE_CALL_ORIGINAL": _H2301["DECLINE_CALL_ORIGINAL"],
        "DECLINE_CALL_STUB_ADDRESS": _H2301["DECLINE_CALL_STUB_ADDRESS"],
        "DECLINE_CALL_STUB": _DECLINE_CALL_STUB_2301,
        "DECLINE_CALL_JUMP": _make_decline_call_jump_2301(),
        "DISPATCH_HOOK": _H2301["DISPATCH_HOOK"],
        "DISPATCH_ORIGINAL": _H2301["DISPATCH_ORIGINAL"],
        "DISPATCH_STUB_ADDRESS": _H2301["DISPATCH_STUB_ADDRESS"],
        "DISPATCH_STUB": _DISPATCH_STUB_2301,
        "DISPATCH_JUMP": _make_dispatch_jump_2301(),
        "TICK_HOOK": _H2301["TICK_HOOK"],
        "TICK_ORIGINAL": _H2301["TICK_ORIGINAL"],
        "CLEARCHAT_STR": _H2301["CLEARCHAT_STR"],
        "make_stub": _make_main_stub_2301,
        "make_spawn_stub": _make_spawn_stub_2301,
        "make_gold_stub": _make_gold_jump_2301,
        "make_clear_stub": _make_clear_stub_2301,
        "make_we_stub": _make_we_stub_2301,
        "make_replace_stub": _make_router_2301,
        "make_helper": _make_helper_2301,
        "make_hook_jump": _make_hook_jump_2301,
        "make_replace_jump": _make_replace_jump_2301,
        "make_tick_jump": _make_tick_jump_2301,
      },
    },
    "2801": {
      "slash-prefix": {
        "SOURCE_SHA256": _2801_SHA256,
        "IMAGE_BASE": 0x140000000,
        "HOOK": _H2801["HOOK"],
        "ORIGINAL": _H2801["ORIGINAL"],
        "STUB_ADDRESS": _H2801["STUB_ADDRESS"],
        "SPAWN_STUB_ADDRESS": _H2801["SPAWN_STUB_ADDRESS"],
        "GOLD_STUB_ADDRESS": _H2801["SPAWN_STUB_ADDRESS"] + len(_make_spawn_stub_2801()),
        "WE_STUB_ADDRESS": _H2801["WE_STUB_ADDRESS"],
        "HELPER_ADDRESS": _H2801["HELPER_CAVES"][0][0],
        "HELPER_SIZE": sum(len(piece) for _va, piece in _HELPER_2801_PIECES)
                       + len(_HELPER_2801_DATA_BLOCK),
        "CLEAR_STUB_ADDRESS": _H2801["CLEAR_STUB_ADDRESS"],
        "REPLACE_HOOK": _H2801["REPLACE_HOOK"],
        "REPLACE_ORIGINAL": _H2801["REPLACE_ORIGINAL"],
        "REPLACE_STUB_ADDRESS": _H2801["REPLACE_STUB_ADDRESS"],
        "TRAMPOLINE_ADDRESS": _H2801["TRAMPOLINE_ADDRESS"],
        "TRAMPOLINE": _make_trampoline_2801(),
        "LOCAL_SCAN_ADDRESS": _H2801["LOCAL_SCAN_ADDRESS"],
        "LOCAL_SCAN": _LOCAL_SCAN_2801,
        "LOCAL_TABLE_ADDRESS": _H2801["LOCAL_TABLE_ADDRESS"],
        "LOCAL_ROW_SIZE": _H2801["LOCAL_ROW_SIZE"],
        "LOCAL_TABLE_ROWS": _H2801["LOCAL_TABLE_ROWS"],
        "MISS_ROUTER_ADDRESS": _H2801["MISS_ROUTER_ADDRESS"],
        "MISS_ROUTER": _MISS_ROUTER_2801,
        "SEND_REPLAY_ADDRESS": _H2801["SEND_REPLAY_ADDRESS"],
        "SEND_REPLAY": _SEND_REPLAY_2801,
        "SEND_HOOK": _H2801["SEND_HOOK"],
        "SEND_ORIGINAL": _H2801["SEND_ORIGINAL"],
        "SEND_STUB_ADDRESS": _H2801["SEND_STUB_ADDRESS"],
        "SEND_STUB": _SEND_STUB_2801,
        "SEND_HOOK_JUMP": _make_send_hook_2801(),
        "SLOT_CLIENT": _H2801["SLOT_CLIENT"],
        "SLOT_SITE": _H2801["SLOT_SITE"],
        "SLOT_CONT": _H2801["SLOT_CONT"],
        "SEND_CLEANUP": _H2801["SEND_CLEANUP"],
        "SHARED_ROUTER_ADDRESS": _H2801["SHARED_ROUTER_ADDRESS"],
        "SHARED_ROUTER": _SHARED_ROUTER_2801,
        "ROUTE_HOOK": _H2801["ROUTE_HOOK"],
        "ROUTE_ORIGINAL": _H2801["ROUTE_ORIGINAL"],
        "ROUTE_STUB_ADDRESS": _H2801["ROUTE_STUB_ADDRESS"],
        "ROUTE_STUB": _ROUTE_STUB_2801,
        "ROUTE_HOOK_JUMP": _make_route_jump_2801(),
        "DECLINE_MARK_HOOK": _H2801["DECLINE_MARK_HOOK"],
        "DECLINE_MARK_ORIGINAL": _H2801["DECLINE_MARK_ORIGINAL"],
        "DECLINE_MARK_STUB_ADDRESS": _H2801["DECLINE_MARK_STUB_ADDRESS"],
        "DECLINE_MARK_STUB": _DECLINE_MARK_STUB_2801,
        "DECLINE_MARK_JUMP": _make_decline_mark_jump_2801(),
        "DECLINE_CALL_HOOK": _H2801["DECLINE_CALL_HOOK"],
        "DECLINE_CALL_ORIGINAL": _H2801["DECLINE_CALL_ORIGINAL"],
        "DECLINE_CALL_STUB_ADDRESS": _H2801["DECLINE_CALL_STUB_ADDRESS"],
        "DECLINE_CALL_STUB": _DECLINE_CALL_STUB_2801,
        "DECLINE_CALL_JUMP": _make_decline_call_jump_2801(),
        "DISPATCH_HOOK": _H2801["DISPATCH_HOOK"],
        "DISPATCH_ORIGINAL": _H2801["DISPATCH_ORIGINAL"],
        "DISPATCH_STUB_ADDRESS": _H2801["DISPATCH_STUB_ADDRESS"],
        "DISPATCH_STUB": _DISPATCH_STUB_2801,
        "DISPATCH_JUMP": _make_dispatch_jump_2801(),
        "TICK_HOOK": _H2801["TICK_HOOK"],
        "TICK_ORIGINAL": _H2801["TICK_ORIGINAL"],
        "CLEARCHAT_STR": _H2801["CLEARCHAT_STR"],
        "make_stub": _make_main_stub_2801,
        "make_spawn_stub": _make_spawn_stub_2801,
        "make_gold_stub": _make_gold_jump_2801,
        "make_clear_stub": _make_clear_stub_2801,
        "make_we_stub": _make_we_stub_2801,
        "make_replace_stub": _make_router_2801,
        "make_helper": _make_helper_2801,
        "make_hook_jump": _make_hook_jump_2801,
        "make_replace_jump": _make_replace_jump_2801,
        "make_tick_jump": _make_tick_jump_2801,
      },
    },
}


if __name__ == "__main__":
    main()
