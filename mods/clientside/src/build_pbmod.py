"""Build the clientside patch definitions and optionally export `.pbmod` files.

The launcher uses `default_mods(source)` directly in memory; `.pbmod` files are
an optional portable export format:

    python -m mods.clientside.src.build_pbmod --out <dir>
"""
import argparse
from pathlib import Path
import os
import struct

from . import pbmod, unlock_1207


def creative_unlocker():
    return {
        "name": "creative-unlocker",
        "version": "1.3.0",
        "target_build": 2026121207,
        "target_sha256": unlock_1207.SOURCE_SHA256,
        "description": ("Removes local command gates: operator block, /day /night /time "
                        "/weather, /visit mirror, and the creative-inventory state gate "
                        "plus item lookup. Local effects only; server permissions "
                        "are unchanged."),
        "patches": [{"name": name, "va": va, "original": original, "patch": replacement}
                    for name, va, original, replacement in unlock_1207.SCALAR_PATCHES],
    }


def test_realm():
    return {
        "name": "test-realm",
        "version": "0.1.0",
        "target_build": 2026121207,
        "target_sha256": unlock_1207.SOURCE_SHA256,
        "description": ("Skips the /test owner gate so the client runs its local test "
                        "scenario. Unverified: the realm switch and its return path have "
                        "not been exercised in a real client."),
        "patches": [{"name": name, "va": va, "original": original, "patch": replacement}
                    for name, va, original, replacement in unlock_1207.TEST_REALM_PATCHES],
    }


def v_trigger(source):
    """Package the /v trigger bridge in PE header slack."""
    import pefile
    from ...mitm.commands import v_bridge_1207 as bridge

    pe = pefile.PE(data=bytes(source), fast_load=True)
    cave = bridge.STUB_OFFSET
    spare = pe.OPTIONAL_HEADER.SizeOfHeaders - cave
    stub_address = bridge.IMAGE_BASE + cave
    stub = bridge.make_stub(stub_address)
    if len(stub) > spare:
        raise ValueError("stub does not fit the PE-header padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty PE-header padding is unavailable")
    hook = bridge.relative(b"\xe9", bridge.HOOK, stub_address)
    return {
        "name": "v-trigger",
        "version": "0.3.0",
        "target_build": 2026121207,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Turns the literal /v token into the reserved ping nonce that the "
                        "proxy and the emulator read as a vanish toggle. The client "
                        "consumes /v before any server sees it, so this is the only way to "
                        "send it."),
        "patches": [
            {"name": "stub", "offset": cave,
             "original": source[cave:cave + len(stub)],
             "patch": stub},
            {"name": "hook", "va": bridge.HOOK,
             "original": bridge.ORIGINAL,
             "patch": hook + b"\x90" * (len(bridge.ORIGINAL) - len(hook))},
        ],
    }


def tp_command(source):
    """Package the .tp / /tp coordinate bridge (chat-path hook)."""
    import pefile
    from . import tp_bridge_1207 as bridge

    pe = pefile.PE(data=bytes(source), fast_load=True)
    text = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".text")
    stub_address = bridge.IMAGE_BASE + text.VirtualAddress + text.Misc_VirtualSize
    stub = bridge.make_stub(stub_address)
    cave = text.PointerToRawData + text.Misc_VirtualSize
    spare = text.SizeOfRawData - text.Misc_VirtualSize
    if len(stub) > spare:
        raise ValueError("stub does not fit the section padding")
    header = text.get_file_offset() + 8
    hook = bridge.relative(b"\xe9", bridge.HOOK, stub_address)
    return {
        "name": "tp-command",
        "version": "0.1.0",
        "target_build": 2026121207,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Intercepts .tp <x> <y> <z> and /tp <x> <y> <z> (and ~ "
                        "relative coordinates) on the chat submit path and calls the "
                        "client's local coordinate-teleport routine directly, with no "
                        "operator/state gate. The client then streams its new pose "
                        "upstream like normal movement."),
        "patches": [
            {"name": "map-stub-padding", "offset": header,
             "original": struct.pack("<I", text.Misc_VirtualSize),
             "patch": struct.pack("<I", text.SizeOfRawData)},
            {"name": "stub", "offset": cave,
             "original": source[cave:cave + len(stub)],
             "patch": stub},
            {"name": "hook", "va": bridge.HOOK,
             "original": bridge.ORIGINAL,
             "patch": hook + b"\x90" * (len(bridge.ORIGINAL) - len(hook))},
        ],
    }


def god_mode(source):
    """Package the `.godmode` (alias `.god`) damage-immunity toggle, `.heal`, and damage hook."""
    import pefile
    from . import god_mode_1207 as bridge

    pe = pefile.PE(data=bytes(source), fast_load=True)
    data = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".data")
    old_size = data.Misc_VirtualSize
    spare = data.SizeOfRawData - old_size
    cave = data.PointerToRawData + old_size
    stub_address = bridge.IMAGE_BASE + data.VirtualAddress + old_size
    if stub_address != bridge.STUB_ADDRESS:
        raise ValueError("unexpected .data padding address")
    stub = bridge.make_stub(stub_address)
    if len(stub) > spare:
        raise ValueError("god-mode stub does not fit .data padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty .data padding is unavailable")
    header = data.get_file_offset()
    return {
        "name": "god-mode",
        "version": "0.3.0",
        "target_build": 2026121207,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Adds `.godmode` (and `/godmode`, with `.god`/`/god` as aliases) "
                        "as a local toggle that makes the client's damage function return "
                        "immediately, preventing health loss and death while enabled, plus "
                        "`.heal` (and `/heal`) to set local health to max health without "
                        "dispatcher gates. Both chat lines are consumed locally and print a "
                        "notice."),
        "patches": [
            {"name": "map-data-padding", "offset": header + 8,
             "original": struct.pack("<I", old_size),
             "patch": struct.pack("<I", data.SizeOfRawData)},
            {"name": "data-executable", "offset": header + 0x24,
             "original": struct.pack("<I", data.Characteristics),
             "patch": struct.pack("<I", data.Characteristics | 0x20000000)},
            {"name": "stub", "offset": cave,
             "original": source[cave:cave + len(stub)],
             "patch": stub},
            {"name": "chat-hook", "va": bridge.CHAT_HOOK,
             "original": bridge.CHAT_ORIGINAL,
             "patch": bridge.make_chat_jump(stub_address)},
            {"name": "damage-hook", "va": bridge.DAMAGE_HOOK,
             "original": bridge.DAMAGE_ORIGINAL,
             "patch": bridge.make_damage_jump(stub_address)},
        ],
    }


def speed_command(source):
    """Package the `.speed 1-5` speed-stat command and per-tick stat hook."""
    import pefile
    from . import speed_1207 as bridge

    pe = pefile.PE(data=bytes(source), fast_load=True)
    tls = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".tls")
    old_size = tls.Misc_VirtualSize
    spare = tls.SizeOfRawData - old_size
    cave = tls.PointerToRawData + old_size
    stub_address = bridge.IMAGE_BASE + tls.VirtualAddress + old_size
    if stub_address != bridge.STUB_ADDRESS:
        raise ValueError("unexpected .tls padding address")
    stub = bridge.make_stub(stub_address)
    if len(stub) > spare:
        raise ValueError("speed-command stub does not fit .tls padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty .tls padding is unavailable")
    header = tls.get_file_offset()
    return {
        "name": "speed-command",
        "version": "0.2.0",
        "target_build": 2026121207,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Adds `.speed <1-5>` (and `/speed <1-5>`) as a local client-side "
                        "speed-stat multiplier. The chat line is consumed locally; the "
                        "per-tick speed stat at client+0xe6c4 (the same stat Boots of "
                        "Swiftness raises) is multiplied before it is stored, so the "
                        "Equipment speed readout and movement scale together."),
        "patches": [
            {"name": "map-tls-padding", "offset": header + 8,
             "original": struct.pack("<I", old_size),
             "patch": struct.pack("<I", tls.SizeOfRawData)},
            {"name": "tls-executable", "offset": header + 0x24,
             "original": struct.pack("<I", tls.Characteristics),
             "patch": struct.pack("<I", tls.Characteristics | 0x20000000)},
            {"name": "stub", "offset": cave,
             "original": source[cave:cave + len(stub)],
             "patch": stub},
            {"name": "chat-hook", "va": bridge.CHAT_HOOK,
             "original": bridge.CHAT_ORIGINAL,
             "patch": bridge.make_chat_jump(stub_address)},
            {"name": "stat-hook", "va": bridge.STAT_HOOK,
             "original": bridge.STAT_ORIGINAL,
             "patch": bridge.make_stat_jump(stub_address)},
        ],
    }


def slash_prefix(source):
    """Package the `/` custom-command prefix hook, `/spawn` and Hall spawn helper."""
    import pefile
    from . import slash_prefix_1207 as bridge

    pe = pefile.PE(data=bytes(source), fast_load=True)
    xdata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".xdata")
    idata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".idata")
    rsrc = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".rsrc")
    pdata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".pdata")
    xcave = xdata.PointerToRawData + xdata.Misc_VirtualSize
    icave = idata.PointerToRawData + idata.Misc_VirtualSize
    rcave = rsrc.PointerToRawData + rsrc.Misc_VirtualSize
    pcave = pdata.PointerToRawData + pdata.Misc_VirtualSize
    xspare = xdata.SizeOfRawData - xdata.Misc_VirtualSize
    ispare = idata.SizeOfRawData - idata.Misc_VirtualSize
    rspare = rsrc.SizeOfRawData - rsrc.Misc_VirtualSize
    pspare = pdata.SizeOfRawData - pdata.Misc_VirtualSize
    stub = bridge.make_stub()
    spawn_stub = bridge.make_spawn_stub()
    gold_stub = bridge.make_gold_stub()
    clear_stub = bridge.make_clear_stub()
    we_stub = bridge.make_we_stub()
    helper = bridge.make_helper(bridge.load_hall_spawn())
    if len(stub) > xspare:
        raise ValueError("slash-prefix stub does not fit .xdata padding")
    if len(spawn_stub) + len(gold_stub) + len(clear_stub) > ispare:
        raise ValueError("slash-prefix spawn/gold/clear stubs do not fit .idata padding")
    if bridge.IMAGE_BASE + rsrc.VirtualAddress + rsrc.Misc_VirtualSize != bridge.WE_STUB_ADDRESS:
        raise ValueError("unexpected .rsrc padding address")
    if len(we_stub) > rspare:
        raise ValueError("slash-prefix worldedit stub does not fit .rsrc padding")
    if bridge.IMAGE_BASE + pdata.VirtualAddress + pdata.Misc_VirtualSize != bridge.HELPER_ADDRESS:
        raise ValueError("unexpected .pdata padding address")
    if len(helper) > pspare:
        raise ValueError("slash-prefix spawn helper does not fit .pdata padding")
    if source[xcave:xcave + xspare] != bytes(xspare):
        raise ValueError("expected empty .xdata padding is unavailable")
    if source[icave:icave + ispare] != bytes(ispare):
        raise ValueError("expected empty .idata padding is unavailable")
    if source[rcave:rcave + rspare] != bytes(rspare):
        raise ValueError("expected empty .rsrc padding is unavailable")
    if source[pcave:pcave + pspare] != bytes(pspare):
        raise ValueError("expected empty .pdata padding is unavailable")
    gold_at = icave + len(spawn_stub)
    if (bridge.IMAGE_BASE + idata.VirtualAddress + idata.Misc_VirtualSize
            + len(spawn_stub) != bridge.GOLD_STUB_ADDRESS):
        raise ValueError("unexpected gold stub address")
    clear_at = gold_at + len(gold_stub)
    if (bridge.IMAGE_BASE + idata.VirtualAddress + idata.Misc_VirtualSize
            + len(spawn_stub) + len(gold_stub) != bridge.CLEAR_STUB_ADDRESS):
        raise ValueError("unexpected clear stub address")
    return {
        "name": "slash-prefix",
        "version": "0.4.0",
        "target_build": 2026121207,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Makes single `/` a custom-command prefix: `/foo` becomes "
                        "`.foo`, `//foo` stays a vanilla slash command. `/c` and "
                        "`/s` force local creative/survival (with `/s <mob>` still "
                        "summoning), `/fly` runs the stock creative fly toggle, "
                        "`/clearchat` clears chat and `/cc`/`/cls` alias it, "
                        "`/gold <n>` sets the client's coins, `/spawn` teleports to "
                        "the Hall spawn point in the Hall, `/setspawn` and "
                        "`/spawnpoint` update it, `/summon` is forwarded to `.s`, "
                        "and `/hub` moves to the Hall spawn point and becomes `.hub` "
                        "for the proxy's Hall join."),
        "patches": [
            {"name": "map-xdata-padding", "offset": xdata.get_file_offset() + 8,
             "original": struct.pack("<I", xdata.Misc_VirtualSize),
             "patch": struct.pack("<I", xdata.SizeOfRawData)},
            {"name": "xdata-executable", "offset": xdata.get_file_offset() + 0x24,
             "original": struct.pack("<I", xdata.Characteristics),
             "patch": struct.pack("<I", xdata.Characteristics | 0x20000000)},
            {"name": "stub", "offset": xcave,
             "original": source[xcave:xcave + len(stub)],
             "patch": stub},
            {"name": "map-idata-padding", "offset": idata.get_file_offset() + 8,
             "original": struct.pack("<I", idata.Misc_VirtualSize),
             "patch": struct.pack("<I", idata.SizeOfRawData)},
            {"name": "idata-executable", "offset": idata.get_file_offset() + 0x24,
             "original": struct.pack("<I", idata.Characteristics),
             "patch": struct.pack("<I", idata.Characteristics | 0x20000000)},
            {"name": "spawn-stub", "offset": icave,
             "original": source[icave:icave + len(spawn_stub)],
             "patch": spawn_stub},
            {"name": "gold-stub", "offset": gold_at,
             "original": source[gold_at:gold_at + len(gold_stub)],
             "patch": gold_stub},
            {"name": "clear-stub", "offset": clear_at,
             "original": source[clear_at:clear_at + len(clear_stub)],
             "patch": clear_stub},
            {"name": "map-rsrc-padding", "offset": rsrc.get_file_offset() + 8,
             "original": struct.pack("<I", rsrc.Misc_VirtualSize),
             "patch": struct.pack("<I", rsrc.SizeOfRawData)},
            {"name": "rsrc-executable", "offset": rsrc.get_file_offset() + 0x24,
             "original": struct.pack("<I", rsrc.Characteristics),
             "patch": struct.pack("<I", rsrc.Characteristics | 0x20000000)},
            {"name": "worldedit-stub", "offset": rcave,
             "original": source[rcave:rcave + len(we_stub)],
             "patch": we_stub},
            {"name": "map-pdata-padding", "offset": pdata.get_file_offset() + 8,
             "original": struct.pack("<I", pdata.Misc_VirtualSize),
             "patch": struct.pack("<I", pdata.SizeOfRawData)},
            {"name": "pdata-executable", "offset": pdata.get_file_offset() + 0x24,
             "original": struct.pack("<I", pdata.Characteristics),
             "patch": struct.pack("<I", pdata.Characteristics | 0x20000000 | 0x80000000)},
            {"name": "spawn-helper", "offset": pcave,
             "original": source[pcave:pcave + len(helper)],
             "patch": helper},
            {"name": "tick-hook", "va": bridge.TICK_HOOK,
             "original": bridge.TICK_ORIGINAL,
             "patch": bridge.make_tick_jump()},
            {"name": "hook", "va": bridge.HOOK,
             "original": bridge.ORIGINAL,
             "patch": bridge.make_hook_jump()},
        ],
    }


def chat_channels(source):
    """Package the channel-aware chat send branch patch."""
    from . import chat_channels_1207 as bridge

    if source.count(bridge.CHAT_BRANCH_ORIGINAL) < 1:
        raise ValueError("unexpected chat send branch bytes")
    return {
        "name": "chat-channels",
        "version": "0.1.0",
        "target_build": 2026121207,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Forces the client's channel-aware chat send branch so "
                        "Global/World/Friends selections are sent as channel_chat "
                        "with their global/friends flags instead of untagged chat."),
        "patches": [{
            "name": "channel-chat-send-branch",
            "va": bridge.CHAT_BRANCH_VA,
            "original": bridge.CHAT_BRANCH_ORIGINAL,
            "patch": bridge.make_patch(),
        }],
    }


def full_illumination(source):
    """Package the embedded terrain shader full-illumination patch."""
    from . import full_illumination_1207 as bridge

    if source.count(bridge.CURVE_ORIGINAL) != 1:
        raise ValueError("expected exactly one embedded shader curve function")
    return {
        "name": "full-illumination",
        "version": "0.1.0",
        "target_build": 2026121207,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Patches the embedded terrain WGSL light curve so blocks in the "
                        "Hall (void sky + sky-light-taken-away) receive full illumination; "
                        "Home and normal dimensions keep the original light curve. Face "
                        "shading and corner AO stay intact."),
        "patches": [{
            "name": "shader-light-curve",
            "va": bridge.CURVE_VA,
            "original": bridge.CURVE_ORIGINAL,
            "patch": bridge.make_patch(),
        }],
    }


def styled_chat_format(source):
    """Package the native styled_chat custom-format hook."""
    import pefile
    from . import styled_chat_1207 as bridge
    pe = pefile.PE(data=bytes(source), fast_load=True)
    cave = pe.get_offset_from_rva(bridge.STUB_ADDRESS - bridge.IMAGE_BASE)
    if source[cave:cave + len(bridge.STUB)] != bytes(len(bridge.STUB)):
        raise ValueError("expected empty .rdata padding is unavailable")
    hook = pe.get_offset_from_rva(bridge.HOOK - bridge.IMAGE_BASE)
    if source[hook:hook + len(bridge.ORIGINAL)] != bridge.ORIGINAL:
        raise ValueError("unexpected original styled_chat instructions")
    return {
        "name": "styled-chat-format",
        "version": "0.1.0",
        "target_build": 2026121207,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Rewrites native styled_chat entries to the custom colored "
                        "Name >> Text format while preserving the real look portrait."),
        "patches": [
            {"name": "stub", "offset": cave,
             "original": source[cave:cave + len(bridge.STUB)],
             "patch": bridge.STUB},
            {"name": "hook", "va": bridge.HOOK,
             "original": bridge.ORIGINAL,
             "patch": bridge.make_hook_jump()},
            {"name": "color-parse", "va": bridge.COLOR_PARSE_VA,
             "original": bridge.COLOR_PARSE_ORIGINAL,
             "patch": bridge.COLOR_PARSE_PATCH},
        ],
    }


def chat_notice(source):
    """Package the local colored chat-notice injection hook."""
    import pefile
    from . import chat_notice_1207 as bridge

    pe = pefile.PE(data=bytes(source), fast_load=True)
    reloc = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".reloc")
    old_size = reloc.Misc_VirtualSize
    spare = reloc.SizeOfRawData - old_size
    cave = reloc.PointerToRawData + old_size
    stub_address = bridge.IMAGE_BASE + reloc.VirtualAddress + old_size
    if stub_address != bridge.STUB_ADDRESS:
        raise ValueError("unexpected reloc padding address")
    stub = bridge.make_stub(stub_address)
    helper = bridge.make_helper(bridge.HELPER_ADDRESS)
    if len(stub) > spare:
        raise ValueError("chat-notice stub does not fit reloc padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty reloc padding is unavailable")
    if bridge.HELPER_OFFSET + len(helper) > pe.OPTIONAL_HEADER.SizeOfHeaders:
        raise ValueError("chat-notice helper does not fit PE header slack")
    if source[bridge.HELPER_OFFSET:bridge.HELPER_OFFSET + len(helper)] != bytes(len(helper)):
        raise ValueError("expected empty PE header slack is unavailable")
    header = reloc.get_file_offset()
    return {
        "name": "chat-notice",
        "version": "0.2.0",
        "target_build": 2026121207,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Intercepts marked error messages from the local server and "
                        "prints them through the client's local chat printer with the "
                        "requested color code instead of showing a red error; a second "
                        "marker summons the Hall snowman through the local summon handler."),
        "patches": [
            {"name": "map-reloc-padding", "offset": header + 8,
             "original": struct.pack("<I", reloc.Misc_VirtualSize),
             "patch": struct.pack("<I", reloc.SizeOfRawData)},
            {"name": "reloc-executable", "offset": header + 0x24,
             "original": struct.pack("<I", reloc.Characteristics),
             "patch": struct.pack("<I", reloc.Characteristics | 0x20000000)},
            {"name": "stub", "offset": cave,
             "original": source[cave:cave + len(stub)],
             "patch": stub},
            {"name": "snowman-helper", "offset": bridge.HELPER_OFFSET,
             "original": source[bridge.HELPER_OFFSET:bridge.HELPER_OFFSET + len(helper)],
             "patch": helper},
            {"name": "hook", "va": bridge.HOOK,
             "original": bridge.ORIGINAL,
             "patch": bridge.make_hook_jump(stub_address)},
        ],
    }


def pose_motion(source):
    """Package the always-send-pose_motion branch patch."""
    from . import pose_motion_1207 as bridge

    if source.count(bridge.POSE_MOTION_BRANCH_ORIGINAL) < 1:
        raise ValueError("unexpected pose-motion branch bytes")
    return {
        "name": "pose-motion",
        "version": "0.1.0",
        "target_build": 2026121207,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Always emits pose_motion with the packed motion u64 "
                        "(including head pitch) instead of bare pose packets."),
        "patches": [{
            "name": "pose-motion-branch",
            "va": bridge.POSE_MOTION_BRANCH_VA,
            "original": bridge.POSE_MOTION_BRANCH_ORIGINAL,
            "patch": bridge.make_patch(),
        }],
    }


def tpa_unlocker():
    """Package the Magic Mirror capability gates used by /tpa, /visit and /home.

    The 1207 client tracks the server's mirror capability in client+0x3bc0 and
    uses it in several independent handlers; /home also checks +0x3bc8.  The
    creative-unlocker package already NOPs the /visit dispatcher gate at
    0x14006a093, so that site is deliberately not repeated here (overlapping
    packages are rejected).
    """
    return {
        "name": "tpa-unlocker",
        "version": "1.1.0",
        "target_build": 2026121207,
        "target_sha256": unlock_1207.SOURCE_SHA256,
        "description": ("Bypasses the Magic Mirror capability gates for /tpa, the /tpa "
                        "send helper, the /visit helper, /home, and the friends-panel "
                        "mirror checks. Local effects only; the server still validates "
                        "teleports and joins."),
        "patches": [
            {"name": "tpa-mirror-gate", "va": 0x1400DF830,
             "original": bytes.fromhex("7518"), "patch": bytes.fromhex("eb18")},
            {"name": "tpa-send-helper-mirror-gate", "va": 0x1400DFF12,
             "original": bytes.fromhex("7518"), "patch": bytes.fromhex("eb18")},
            {"name": "tpa-offline-branch-mirror-gate", "va": 0x1400DF959,
             "original": bytes.fromhex("0f845b020000"),
             "patch": bytes.fromhex("909090909090")},
            {"name": "visit-helper-mirror-gate", "va": 0x1400E00BD,
             "original": bytes.fromhex("80b9c03b0000017522"),
             "patch": bytes.fromhex("909090909090909090")},
            {"name": "home-mirror-gate", "va": 0x140069D68,
             "original": bytes.fromhex("741d"), "patch": bytes.fromhex("eb1d")},
            {"name": "friends-panel-mirror-flag", "va": 0x1402C545D,
             "original": bytes.fromhex("0fb6a8c03b0000"),
             "patch": bytes.fromhex("bd010000009090")},
            {"name": "friends-panel-mirror-gate", "va": 0x1402C83E8,
             "original": bytes.fromhex("80b8c03b000000"),
             "patch": bytes.fromhex("80b8c03b0000ff")},
        ],
    }

def summon_unlocker(source):
    """Package the connected-session /summon unblock hook."""
    import pefile
    from . import summon_unlock_1207 as summon

    pe = pefile.PE(data=bytes(source), fast_load=True)
    rdata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".rdata")
    stub = summon.make_stub()
    dot_stub = summon.make_dot_stub()
    cave = rdata.PointerToRawData + rdata.Misc_VirtualSize
    spare = rdata.SizeOfRawData - rdata.Misc_VirtualSize
    if summon.DOT_STUB_OFFSET + len(dot_stub) > spare:
        raise ValueError("summon/dot-summon stubs do not fit rdata padding")
    dot_cave = cave + summon.DOT_STUB_OFFSET
    hook = summon.relative(b"\xe9", summon.HOOK, summon.STUB_ADDRESS)
    dot_jump = summon.relative(b"\xe9", summon.DOT_HOOK, summon.DOT_STUB_ADDRESS)
    dot_patch = dot_jump + b"\x90" * (len(summon.DOT_ORIGINAL) - len(dot_jump))
    header = rdata.get_file_offset()
    return {
        "name": "summon-unlocker",
        "version": "0.2.2",
        "target_build": 2026121207,
        "target_sha256": summon.SOURCE_SHA256,
        "description": ("Routes /summon through the client's local summon handler in connected "
                        "sessions and makes `.s <mob|id> ...` plain chat call that same local handler "
                        "client-side (item specs still fall through to the proxy)."),
        "patches": [
            {"name": "map-rdata-padding", "offset": header + 8,
             "original": struct.pack("<I", rdata.Misc_VirtualSize),
             "patch": struct.pack("<I", rdata.SizeOfRawData)},
            {"name": "rdata-executable", "offset": header + 0x24,
             "original": struct.pack("<I", rdata.Characteristics),
             "patch": struct.pack("<I", rdata.Characteristics | 0x20000000)},
            {"name": "stub", "offset": cave,
             "original": source[cave:cave + len(stub)],
             "patch": stub},
            {"name": "dot-stub", "offset": dot_cave,
             "original": source[dot_cave:dot_cave + len(dot_stub)],
             "patch": dot_stub},
            {"name": "hook", "va": summon.HOOK,
             "original": summon.ORIGINAL,
             "patch": hook + b"\x90"},
            {"name": "dot-hook", "va": summon.DOT_HOOK,
             "original": summon.DOT_ORIGINAL,
             "patch": dot_patch},
        ],
    }


def default_mods(source):
    """Return every built-in clientside mod for the 2026121207 executable."""
    return [
        creative_unlocker(),
        test_realm(),
        v_trigger(source),
        tp_command(source),
        summon_unlocker(source),
        god_mode(source),
        speed_command(source),
        slash_prefix(source),
        pose_motion(source),
        tpa_unlocker(),
        chat_channels(source),
        chat_notice(source),
        styled_chat_format(source),
        full_illumination(source),
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "packages")
    parser.add_argument("--game", type=Path, default=None,
                        help="pristine 2026121207 Pebble.exe")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    game = args.game or Path(os.environ.get("APPDATA", "")) / "Pebble" / "updates" / "2026121207" / "Pebble" / "Pebble.exe"
    if not game.is_file():
        raise SystemExit(f"Game executable not found: {game}")
    mods = default_mods(game.read_bytes())
    for mod in mods:
        target = args.out / f"{mod['name']}.pbmod"
        if target.exists():
            raise SystemExit(f"{target} already exists; move it aside first")
        pbmod.write(target, mod)
        print(f"Wrote {target} ({len(mod['patches'])} patches)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
