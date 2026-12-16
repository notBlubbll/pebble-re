"""Make `/` the custom-command prefix on the 1207 client.

Hooks the connected chat-submit path at `0x140038e0f` (before the `.tp`,
`.godmode`/`.god`, `.heal`, `.speed` and `.s` dot hooks). The hook replaces the
overwritten `mov rdi, [rsp+0xf8]` instruction and then:

- `//<command>` shifts one byte left so the stock slash dispatcher receives
  `/<command>` (vanilla commands stay reachable).
- `/<command>` rewrites the first byte to `.` and continues through the normal
  dot-command chain (`.tp`, `.godmode`/`.god`, `.heal`, `.speed`, `.s`, proxy commands).
- `/c` and `/s` (exactly, no arguments) switch the local game mode directly to
  creative/survival via the client's own mode-apply routine `0x140268ce0`.
  `/s <mob ...>` still rewrites to `.s <mob ...>` so mob summoning is unchanged.
- `/fly` is left as `/fly` so the stock client `/fly` handler runs (creative
  gate, `client+0xe6e1` toggle, `Flying.`/`Landed.` notices).
- `/clearchat` is left as `/clearchat` so the stock client handler clears chat.
  `/cc` and `/cls` call the stock slash dispatcher with `/clearchat` directly.
- `/gold <n>` parses a decimal amount and writes it to the client's coins field
  (`client+0x70c0`), printing `Gold set.` locally.
- `/spawn` teleports to the client's stored spawn point (`client+0xeadc`) by
  writing the position/velocity state the client's coordinate teleport uses.
  In the Hall (`client+0x3bc8 == 1`) the configured Hall spawn point is used
  instead, so `/spawn` always returns to the Hall spawn.
- `/setspawn` and `/spawnpoint` copy the current position to the client spawn
  point and to the configured Hall spawn point, then continue as `.setspawn` /
  `.spawnpoint` so the local server persists it and prints the confirmation.
- `/summon <...>` is rewritten to `.s <...>` so `/summon` keeps reaching the
  client's local summon handler through the existing dot hook.
- `/hub` updates the client spawn point and position to the configured Hall
  spawn point, then becomes `.hub`; the proxy maps `.hub` to the normal Hall
  join, so entering the Hall through `/hub` lands on the Hall spawn.

The main stub lives in the unused `.xdata` section padding; the `/spawn`,
`/gold`, and `/cc`/`/cls` helper live in the unused `.idata` section padding.
The spawn/hub command dispatcher and spawn wrapper live in the unused `.pdata`
section padding. Those sections' virtual sizes are raised to their raw sizes;
the code sections are marked executable (the `.pdata` helper/data also needs
write access because `/setspawn` updates the Hall spawn point at runtime).
Exact 2026121207 build only (SHA-256 8ade...).
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

import pefile

try:
    from . import summon_unlock_1207 as _summon
except ImportError:  # direct script execution
    import summon_unlock_1207 as _summon

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000
HOOK = 0x140038E0F
ORIGINAL = bytes.fromhex("488bbc24f8000000")   # mov rdi, [rsp+0xf8]
XDATA_SECTION = b".xdata"
IDATA_SECTION = b".idata"
STUB_ADDRESS = 0x1426D8E64                     # .xdata VA + old virtual size
SPAWN_STUB_ADDRESS = 0x1426DF25C               # .idata VA + old virtual size
HELPER_ADDRESS = 0x142544A48                   # .pdata VA + old virtual size
HELPER_SPAWN_WRAPPER_OFFSET = 0xDB             # `/spawn` realm-aware wrapper
HELPER_TICK_OFFSET = 0x110                     # per-tick pending `/hub` teleport
HELPER_HALL_SPAWN_OFFSET = 0x1A4               # mutable x,y,z float triple (+4 pad)
HELPER_PENDING_OFFSET = 0x1B4                  # pending `/hub` countdown word
HELPER_HUB_YAW = 1.5707964                     # Hall spawn faces +X (opposite default -pi/2)
HELPER_SIZE = 0x1B6
TICK_HOOK = 0x14022C9A1
TICK_ORIGINAL = bytes.fromhex("488b8ec0e20000")  # mov rcx, [rsi+0xe2c0]
TICK_RESUME = 0x14022C9A8
DEFAULT_HALL_SPAWN = (70.7053, 65.0, 64.4698)
HALL_SPAWN_PATH = (Path(__file__).resolve().parents[3] / "_re" / "state"
                   / "hall" / "spawn.json")


def _jmp(at, target, size=5):
    jump = b"\xe9" + struct.pack("<i", target - (at + 5))
    if len(jump) < size:
        jump += b"\x90" * (size - len(jump))
    return jump


_STUB_RAW = bytes.fromhex(
    "488bbc24f80000004885ff742b803b2f75264883ff02721d807b012f75244889fa48ffca"
    "4889d1488d73014889dff3a44889d7eb03c6032ee9df660100e971ff95fd4883ff02753b"
    "0fb7030d20200000663d2f63740b663d2f73740ce90e010000ba01000000eb0231d2488b"
    "4c2468c681c95e0000004531c0e8fefdb8fde9785896fd4883ff04750e8b030d20202020"
    "3d2f666c7974a14883ff0772308b030d202020203d2f676f6c75228a43040c203c647519"
    "8a43053c2074043c09750e8a43062c303c097705e90f6400004883ff0672358b030d2020"
    "20203d2f73706175270fb743040d20200000663d776e75184883ff06740d8a43063c2074"
    "063c097402eb05e9f06200004883ff0772618b030d202020203d2f73756d75530fb74304"
    "0d20200000663d6d6f75440fb643060c203c6e753a4883ff07740d8a43073c2074063c09"
    "7402eb27c6032ec64301734889f94883e9074889fa4883ea05488d7307488d7b02f3a448"
    "89d7e9c9feffffeb069090909090904883ff0a75138b030d202020203d2f636c657505e9"
    "a8feffffe9ad630000"
)


def _patched_stub():
    stub = bytearray(_STUB_RAW)
    # `/spawn` dispatch -> realm-aware wrapper in the .pdata helper.
    off = 0x103
    if stub[off] != 0xE9:
        raise ValueError("unexpected /spawn dispatch in slash-prefix stub")
    stub[off:off + 5] = _jmp(0x1426D8F67, HELPER_ADDRESS + HELPER_SPAWN_WRAPPER_OFFSET)
    # Before `/clearchat`, route unknown commands to the spawn/hub helper.
    off = 0x16F
    if bytes(stub[off:off + 8]) != bytes.fromhex("eb06909090909090"):
        raise ValueError("unexpected clearchat jump in slash-prefix stub")
    stub[off:off + 8] = _jmp(0x1426D8FD3, HELPER_ADDRESS, 8)
    return bytes(stub)


STUB = _patched_stub()

HELPER_TEMPLATE = bytes.fromhex(
    "4883ff0974154883ff0b74374883ff040f84a2000000e9784519008b030d202020203d2f73657475ed8b43040d202020"
    "203d7370617775de8a43080c203c6e75d5eb358b030d202020203d2f73706175c58b43040d202020203d776e706f75b6"
    "0fb743080d20200000663d696e75a78a430a0c203c74759e4c8b442468f2410f108028e60000f3410f108830e6000041"
    "0f1380dcea0000f3410f1188e4ea0000f20f1105fc000000f30f110dfc000000c6032ee99c4319008b030d202020203d"
    "2f6875620f854cffffff66c705e1000000ffffc6032ee9794319004c8b4424684183b8c83b0000017521f20f1005b200"
    "0000f30f100db2000000410f1380dcea0000f3410f1188e4ea0000e904a7190066833d9c00000000747b83bec83b0000"
    "017572c7864ce60000db0fc93fc78650e6000000000000488b8628e60000483b055f00000075178b8630e600003b0559"
    "000000750966ff0d58000000eb3766c7054d00000000000f1005360000000f118628e600000f118634e600000f57c00f"
    "138640e60000f30f118648e6000090909090909090488b8ec0e20000e9bf7dcefd9090901d698d42000082428af08042"
    "000000000000"
)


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
    struct.pack_into("<3f", helper, HELPER_HALL_SPAWN_OFFSET, *values)
    return bytes(helper)
RSRC_SECTION = b".rsrc"
WE_STUB_ADDRESS = 0x1426EF580                     # .rsrc VA + old virtual size
WE_STUB_BASE = bytes.fromhex(
    "4883ff04722a8b030d202020203d2f73657474264883ff0575163d2f706f73750f0fb643"
    "040c202c313c017703c6032e488b442468e95d9894fd4883ff0474ed8a43043c2074e6"
    "3c0974e2ebe3"
)
SUMMON_SYNC_HELPER_ADDRESS = WE_STUB_ADDRESS + len(WE_STUB_BASE)
if SUMMON_SYNC_HELPER_ADDRESS != _summon.SUMMON_SYNC_HELPER:
    raise ValueError("unexpected summon sync helper address")
WE_STUB = WE_STUB_BASE + _summon.make_sync_helper(SUMMON_SYNC_HELPER_ADDRESS)
SPAWN_STUB = bytes.fromhex(
    "4c8b442468f2410f1080dcea0000f3410f1088e4ea0000410f138028e60000f3410f1188"
    "30e60000410f138034e60000f3410f11883ce600000f57c9410f1108498db88000000031"
    "c0b969000000f348ab49c78038e1000000000000498db8b8e90000b907000000f348ab49"
    "c78040e600000000000041c78048e600000000000041c78074e600000000000049c74060"
    "0000000049c740780000000041c78020e60000ffffffff49c780d0e600000000000041c7"
    "80d8e60000000000004c89c1488d151000000041b80d000000e842d3b3fde92cf495fdc2"
    "a7615265737061776e65642e"
)
GOLD_STUB_ADDRESS = SPAWN_STUB_ADDRESS + len(SPAWN_STUB)  # 0x1426DF340
GOLD_STUB = bytes.fromhex(
    "4c8b44246831c0488d73064889fa4883ea064531c94885d2741f440fb6164183"
    "ea304183fa0977116bc00a4401d041ffc148ffc648ffcaebdc418980c0700000"
    "4c89c1488d151000000041b80c000000e8dbd2b3fde9c5f395fdc2a761476f6c"
    "64207365742e"
)
CLEAR_STUB_ADDRESS = GOLD_STUB_ADDRESS + len(GOLD_STUB)  # 0x1426DF3A6
CLEAR_STUB = bytes.fromhex(
    "4883ff0374164883ff0475458b030d202020203d2f636c73741aeb350fb703660d"
    "2020663d2f6375280fb6430283c8203c63751d488b4c2468488d15528fb3ff9090"
    "906a0a4158e8ee9198fde968f395fdc6032ee99d9affff"
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub():
    return STUB


def make_spawn_stub():
    return SPAWN_STUB


def make_gold_stub():
    return GOLD_STUB


def make_clear_stub():
    return CLEAR_STUB


def make_we_stub():
    return WE_STUB


def make_tick_jump(address=HELPER_ADDRESS):
    return _jmp(TICK_HOOK, address + HELPER_TICK_OFFSET, len(TICK_ORIGINAL))


def make_hook_jump(address=STUB_ADDRESS):
    jump = relative(b"\xe9", HOOK, address)
    return jump + b"\x90" * (len(ORIGINAL) - len(jump))


def _section(pe, name):
    section = next((s for s in pe.sections
                    if s.Name.rstrip(b"\0") == name), None)
    if section is None:
        raise ValueError(f"{name.decode()} section not found")
    return section


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    xdata = _section(pe, XDATA_SECTION)
    idata = _section(pe, IDATA_SECTION)
    rsrc = _section(pe, RSRC_SECTION)
    pdata = _section(pe, b".pdata")
    xcave = xdata.PointerToRawData + xdata.Misc_VirtualSize
    icave = idata.PointerToRawData + idata.Misc_VirtualSize
    rcave = rsrc.PointerToRawData + rsrc.Misc_VirtualSize
    pcave = pdata.PointerToRawData + pdata.Misc_VirtualSize
    xspare = xdata.SizeOfRawData - xdata.Misc_VirtualSize
    ispare = idata.SizeOfRawData - idata.Misc_VirtualSize
    rspare = rsrc.SizeOfRawData - rsrc.Misc_VirtualSize
    pspare = pdata.SizeOfRawData - pdata.Misc_VirtualSize
    helper = make_helper(load_hall_spawn())
    if IMAGE_BASE + xdata.VirtualAddress + xdata.Misc_VirtualSize != STUB_ADDRESS:
        raise ValueError("unexpected .xdata padding address")
    if IMAGE_BASE + idata.VirtualAddress + idata.Misc_VirtualSize != SPAWN_STUB_ADDRESS:
        raise ValueError("unexpected .idata padding address")
    if IMAGE_BASE + rsrc.VirtualAddress + rsrc.Misc_VirtualSize != WE_STUB_ADDRESS:
        raise ValueError("unexpected .rsrc padding address")
    if IMAGE_BASE + pdata.VirtualAddress + pdata.Misc_VirtualSize != HELPER_ADDRESS:
        raise ValueError("unexpected .pdata padding address")
    if len(STUB) > xspare or source[xcave:xcave + xspare] != bytes(xspare):
        raise ValueError("expected empty .xdata padding is unavailable")
    if (len(SPAWN_STUB) + len(GOLD_STUB) + len(CLEAR_STUB) > ispare
            or source[icave:icave + ispare] != bytes(ispare)):
        raise ValueError("expected empty .idata padding is unavailable")
    if len(WE_STUB) > rspare or source[rcave:rcave + rspare] != bytes(rspare):
        raise ValueError("expected empty .rsrc padding is unavailable")
    if len(helper) > pspare or source[pcave:pcave + pspare] != bytes(pspare):
        raise ValueError("expected empty .pdata padding is unavailable")
    if GOLD_STUB_ADDRESS != SPAWN_STUB_ADDRESS + len(SPAWN_STUB):
        raise ValueError("unexpected gold stub address")
    if CLEAR_STUB_ADDRESS != GOLD_STUB_ADDRESS + len(GOLD_STUB):
        raise ValueError("unexpected clear stub address")
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    tick = pe.get_offset_from_rva(TICK_HOOK - IMAGE_BASE)
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original hook instructions")
    if source[tick:tick + len(TICK_ORIGINAL)] != TICK_ORIGINAL:
        raise ValueError("unexpected original tick hook instructions")
    result = bytearray(source)
    result[xcave:xcave + len(STUB)] = STUB
    result[icave:icave + len(SPAWN_STUB)] = SPAWN_STUB
    gold_at = icave + len(SPAWN_STUB)
    result[gold_at:gold_at + len(GOLD_STUB)] = GOLD_STUB
    clear_at = gold_at + len(GOLD_STUB)
    result[clear_at:clear_at + len(CLEAR_STUB)] = CLEAR_STUB
    result[rcave:rcave + len(WE_STUB)] = WE_STUB
    result[pcave:pcave + len(helper)] = helper
    for section in (xdata, idata, rsrc, pdata):
        header = section.get_file_offset()
        struct.pack_into("<I", result, header + 8, section.SizeOfRawData)
        chars = struct.unpack_from("<I", result, header + 0x24)[0]
        extra = 0x20000000
        if section is pdata:
            extra |= 0x80000000
        struct.pack_into("<I", result, header + 0x24, chars | extra)
    result[hook:hook + len(ORIGINAL)] = make_hook_jump()
    result[tick:tick + len(TICK_ORIGINAL)] = make_tick_jump(HELPER_ADDRESS)
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="unmodified 2026121207 Pebble.exe")
    parser.add_argument("output", type=Path, help="new output file; must not already exist")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("source and output must be different files")
    try:
        modified = patch_image(args.source.read_bytes())
        with args.output.open("xb") as out:
            out.write(modified)
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        parser.exit(1, f"Not patched: {exc}\n")
    print(f"Created {args.output}; no existing executable was replaced.")


if __name__ == "__main__":
    main()
