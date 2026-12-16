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
- `/summon <...>` is rewritten to `.s <...>` so `/summon` keeps reaching the
  client's local summon handler through the existing dot hook.
- `/hub` simply becomes `.hub`; the proxy maps `.hub` to the normal Hall join.

The main stub lives in the unused `.xdata` section padding; the `/spawn`,
`/gold`, and `/cc`/`/cls` helper live in the unused `.idata` section padding.
Both sections'
virtual sizes are raised to their raw sizes and they are marked executable.
Exact 2026121207 build only (SHA-256 8ade...).
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000
HOOK = 0x140038E0F
ORIGINAL = bytes.fromhex("488bbc24f8000000")   # mov rdi, [rsp+0xf8]
XDATA_SECTION = b".xdata"
IDATA_SECTION = b".idata"
STUB_ADDRESS = 0x1426D8E64                     # .xdata VA + old virtual size
SPAWN_STUB_ADDRESS = 0x1426DF25C               # .idata VA + old virtual size

STUB = bytes.fromhex(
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
RSRC_SECTION = b".rsrc"
WE_STUB_ADDRESS = 0x1426EF580                     # .rsrc VA + old virtual size
WE_STUB = bytes.fromhex(
    "4883ff04722a8b030d202020203d2f73657474264883ff0575163d2f706f73750f0fb643"
    "040c202c313c017703c6032e488b442468e95d9894fd4883ff0474ed8a43043c2074e6"
    "3c0974e2ebe3"
)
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
    xcave = xdata.PointerToRawData + xdata.Misc_VirtualSize
    icave = idata.PointerToRawData + idata.Misc_VirtualSize
    rcave = rsrc.PointerToRawData + rsrc.Misc_VirtualSize
    xspare = xdata.SizeOfRawData - xdata.Misc_VirtualSize
    ispare = idata.SizeOfRawData - idata.Misc_VirtualSize
    rspare = rsrc.SizeOfRawData - rsrc.Misc_VirtualSize
    if IMAGE_BASE + xdata.VirtualAddress + xdata.Misc_VirtualSize != STUB_ADDRESS:
        raise ValueError("unexpected .xdata padding address")
    if IMAGE_BASE + idata.VirtualAddress + idata.Misc_VirtualSize != SPAWN_STUB_ADDRESS:
        raise ValueError("unexpected .idata padding address")
    if IMAGE_BASE + rsrc.VirtualAddress + rsrc.Misc_VirtualSize != WE_STUB_ADDRESS:
        raise ValueError("unexpected .rsrc padding address")
    if len(STUB) > xspare or source[xcave:xcave + xspare] != bytes(xspare):
        raise ValueError("expected empty .xdata padding is unavailable")
    if (len(SPAWN_STUB) + len(GOLD_STUB) + len(CLEAR_STUB) > ispare
            or source[icave:icave + ispare] != bytes(ispare)):
        raise ValueError("expected empty .idata padding is unavailable")
    if len(WE_STUB) > rspare or source[rcave:rcave + rspare] != bytes(rspare):
        raise ValueError("expected empty .rsrc padding is unavailable")
    if GOLD_STUB_ADDRESS != SPAWN_STUB_ADDRESS + len(SPAWN_STUB):
        raise ValueError("unexpected gold stub address")
    if CLEAR_STUB_ADDRESS != GOLD_STUB_ADDRESS + len(GOLD_STUB):
        raise ValueError("unexpected clear stub address")
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original hook instructions")
    result = bytearray(source)
    result[xcave:xcave + len(STUB)] = STUB
    result[icave:icave + len(SPAWN_STUB)] = SPAWN_STUB
    gold_at = icave + len(SPAWN_STUB)
    result[gold_at:gold_at + len(GOLD_STUB)] = GOLD_STUB
    clear_at = gold_at + len(GOLD_STUB)
    result[clear_at:clear_at + len(CLEAR_STUB)] = CLEAR_STUB
    result[rcave:rcave + len(WE_STUB)] = WE_STUB
    for section in (xdata, idata, rsrc):
        header = section.get_file_offset()
        struct.pack_into("<I", result, header + 8, section.SizeOfRawData)
        chars = struct.unpack_from("<I", result, header + 0x24)[0]
        struct.pack_into("<I", result, header + 0x24, chars | 0x20000000)
    result[hook:hook + len(ORIGINAL)] = make_hook_jump()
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
