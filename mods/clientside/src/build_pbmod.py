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
        "target_build": 2026121602,
        "target_sha256": unlock_1207.SOURCE_SHA256,
        "description": ("Removes local command gates: operator block, /day /night /time "
                        "/weather, /visit mirror, and the rewritten creative-inventory "
                        "14-gate cluster plus its two hard-denied ids. Local effects only; "
                        "server permissions are unchanged."),
        "patches": [{"name": name, "va": va, "original": original, "patch": replacement}
                    for name, va, original, replacement in unlock_1207.SCALAR_PATCHES],
    }


def test_realm():
    return {
        "name": "test-realm",
        "version": "0.1.0",
        "target_build": 2026121602,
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
        "target_build": 2026121602,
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
    from . import tp_bridge_1207 as bridge

    stub = bridge.make_stub(bridge.STUB_ADDRESS)
    hook = bridge.relative(b"\xe9", bridge.HOOK, bridge.STUB_ADDRESS)
    return {
        "name": "tp-command",
        "version": "0.2.0",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Intercepts .tp <x> <y> <z> and /tp <x> <y> <z> (and ~ "
                        "relative coordinates) on the chat submit path and calls the "
                        "client's local coordinate-teleport routine directly, with no "
                        "operator/state gate. The client then streams its new pose "
                        "upstream like normal movement."),
        "patches": [
            {"name": "stub", "va": bridge.STUB_ADDRESS,
             "original": bytes(len(stub)), "patch": stub},
            {"name": "hook", "va": bridge.HOOK,
             "original": bridge.ORIGINAL,
             "patch": hook + b"\x90" * (len(bridge.ORIGINAL) - len(hook))},
        ],
    }


def god_mode(source):
    """Package the `.godmode` (alias `.god`) damage-immunity toggle, `.heal`, and damage hook."""
    from . import god_mode_1207 as bridge

    stub = bridge.make_stub(bridge.STUB_ADDRESS)
    return {
        "name": "god-mode",
        "version": "0.4.0",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Adds `.godmode` (and `/godmode`, with `.god`/`/god` as aliases) "
                        "as a local toggle that makes the client's damage function return "
                        "immediately, preventing health loss and death while enabled, plus "
                        "`.heal` (and `/heal`) to set local health to max health without "
                        "dispatcher gates. Both chat lines are consumed locally and print a "
                        "notice."),
        "patches": [
            {"name": "stub", "va": bridge.STUB_ADDRESS,
             "original": bytes(len(stub)), "patch": stub},
            {"name": "chat-hook", "va": bridge.CHAT_HOOK,
             "original": bridge.CHAT_ORIGINAL,
             "patch": bridge.make_chat_jump(bridge.STUB_ADDRESS)},
            {"name": "damage-hook", "va": bridge.DAMAGE_HOOK,
             "original": bridge.DAMAGE_ORIGINAL,
             "patch": bridge.make_damage_jump(bridge.STUB_ADDRESS)},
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
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Adds `.speed <1-5>` (and `/speed <1-5>`) as a local client-side "
                        "speed-stat multiplier. The chat line is consumed locally; the "
                        "per-tick speed stat at client+0x145EC (the same stat Boots of "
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


def slash_prefix(source, worldedit_routing="local"):
    """Package the `/` custom-command prefix hook, `/spawn` and Hall spawn helper."""
    import pefile
    from . import slash_prefix_1207 as bridge

    if worldedit_routing not in bridge.ROUTINGS:
        raise ValueError(f"unknown WorldEdit routing: {worldedit_routing!r}")
    pe = pefile.PE(data=bytes(source), fast_load=True)
    xdata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".xdata")
    idata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".idata")
    rsrc = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".rsrc")
    xcave = xdata.PointerToRawData + xdata.Misc_VirtualSize
    icave = idata.PointerToRawData + idata.Misc_VirtualSize
    rcave = rsrc.PointerToRawData + rsrc.Misc_VirtualSize
    xspare = xdata.SizeOfRawData - xdata.Misc_VirtualSize
    ispare = idata.SizeOfRawData - idata.Misc_VirtualSize
    rspare = rsrc.SizeOfRawData - rsrc.Misc_VirtualSize
    stub = bridge.make_stub(worldedit_routing)
    spawn_stub = bridge.make_spawn_stub()
    gold_stub = bridge.make_gold_stub()
    clear_stub = bridge.make_clear_stub()
    we_stub = bridge.make_we_stub()
    replace_stub = bridge.make_replace_stub(worldedit_routing)
    helper = bridge.make_helper(bridge.load_hall_spawn())
    if len(stub) > xspare:
        raise ValueError("slash-prefix stub does not fit .xdata padding")
    if len(spawn_stub) + len(gold_stub) > ispare:
        raise ValueError("slash-prefix spawn/gold stubs do not fit .idata padding")
    if bridge.IMAGE_BASE + rsrc.VirtualAddress + rsrc.Misc_VirtualSize != bridge.WE_STUB_ADDRESS:
        raise ValueError("unexpected .rsrc padding address")
    if len(we_stub) > rspare:
        raise ValueError("slash-prefix worldedit stub does not fit .rsrc padding")
    if source[xcave:xcave + xspare] != bytes(xspare):
        raise ValueError("expected empty .xdata padding is unavailable")
    if source[icave:icave + ispare] != bytes(ispare):
        raise ValueError("expected empty .idata padding is unavailable")
    if source[rcave:rcave + rspare] != bytes(rspare):
        raise ValueError("expected empty .rsrc padding is unavailable")
    gold_at = icave + len(spawn_stub)
    if (bridge.IMAGE_BASE + idata.VirtualAddress + idata.Misc_VirtualSize
            + len(spawn_stub) != bridge.GOLD_STUB_ADDRESS):
        raise ValueError("unexpected gold stub address")
    if len(helper) != bridge.HELPER_SIZE:
        raise ValueError("unexpected spawn helper size")
    return {
        "name": "slash-prefix",
        "version": "0.6.4",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Makes single `/` a custom-command prefix: `/foo` becomes "
                        "`.foo`, `//foo` stays a vanilla slash command. `/c` and "
                        "`/s` force local creative/survival, `/fly` toggles local "
                        "flying when the fly capability is set, `/clearchat` clears "
                        "chat and `/cc`/`/cls` alias it, `/gold <n>` sets the "
                        "client's coins, `/spawn` teleports to the client spawn point "
                        "or Hall spawn, `/setspawn`/`/spawnpoint` update both, "
                        "`/summon` is forwarded to `.s`, `/hub` arms the Hall "
                        "spawn snap and becomes `.hub` for the proxy's Hall join, "
                        "`/hall` arms the same snap and becomes `.hall` for the "
                        "read-only real Hall join, "
                        "and `//replace`/`//copy`/`//paste` are routed to "
                        "`.replace`/`.copy`/`.paste` for WorldEdit in local routing "
                        "mode. With server routing (proxy/official), `//` lines are "
                        "left untouched for the server's WorldEdit."),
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
            {"name": "map-rsrc-padding", "offset": rsrc.get_file_offset() + 8,
             "original": struct.pack("<I", rsrc.Misc_VirtualSize),
             "patch": struct.pack("<I", rsrc.SizeOfRawData)},
            {"name": "rsrc-executable", "offset": rsrc.get_file_offset() + 0x24,
             "original": struct.pack("<I", rsrc.Characteristics),
             "patch": struct.pack("<I", rsrc.Characteristics | 0x20000000)},
            {"name": "worldedit-stub", "offset": rcave,
             "original": source[rcave:rcave + len(we_stub)],
             "patch": we_stub},
            {"name": "slash-we-replace", "va": bridge.REPLACE_STUB_ADDRESS,
             "original": bytes(len(replace_stub)), "patch": replace_stub},
            {"name": "slash-we-replace-hook", "va": bridge.REPLACE_HOOK,
             "original": bridge.REPLACE_ORIGINAL, "patch": bridge.make_replace_jump()},
            {"name": "clear-stub", "va": bridge.CLEAR_STUB_ADDRESS,
             "original": bytes(len(clear_stub)), "patch": clear_stub},
            {"name": "spawn-helper", "va": bridge.HELPER_ADDRESS,
             "original": bytes(len(helper)), "patch": helper},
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
        "target_build": 2026121602,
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
    """Package the archived embedded terrain shader full-illumination patch."""
    from ..archive import full_illumination_1207 as bridge

    if source.count(bridge.CURVE_ORIGINAL) != 1:
        raise ValueError("expected exactly one embedded shader curve function")
    return {
        "name": "full-illumination",
        "version": "0.1.0",
        "target_build": 2026121602,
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
    rdata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".rdata")
    cave = pe.get_offset_from_rva(bridge.STUB_ADDRESS - bridge.IMAGE_BASE)
    if source[cave:cave + len(bridge.STUB)] != bytes(len(bridge.STUB)):
        raise ValueError("expected empty .rdata padding is unavailable")
    extra = pe.get_offset_from_rva(bridge.STUB_EXTRA_ADDRESS - bridge.IMAGE_BASE)
    if source[extra:extra + len(bridge._STUB_EXTRA)] != bytes(len(bridge._STUB_EXTRA)):
        raise ValueError("expected empty .rdata extra space is unavailable")
    hook = pe.get_offset_from_rva(bridge.HOOK - bridge.IMAGE_BASE)
    if source[hook:hook + len(bridge.ORIGINAL)] != bridge.ORIGINAL:
        raise ValueError("unexpected original styled_chat instructions")
    color = pe.get_offset_from_rva(bridge.COLOR_PARSE_VA - bridge.IMAGE_BASE)
    if source[color:color + len(bridge.COLOR_PARSE_ORIGINAL)] != bridge.COLOR_PARSE_ORIGINAL:
        raise ValueError("unexpected original text color-parse instructions")
    style_hook = pe.get_offset_from_rva(bridge.GRADIENT_STYLE_HOOK_VA - bridge.IMAGE_BASE)
    if source[style_hook:style_hook + len(bridge.GRADIENT_STYLE_HOOK_ORIGINAL)] != bridge.GRADIENT_STYLE_HOOK_ORIGINAL:
        raise ValueError("unexpected original gradient style hook")
    color_hook = pe.get_offset_from_rva(bridge.GRADIENT_COLOR_HOOK_VA - bridge.IMAGE_BASE)
    if source[color_hook:color_hook + len(bridge.GRADIENT_COLOR_HOOK_ORIGINAL)] != bridge.GRADIENT_COLOR_HOOK_ORIGINAL:
        raise ValueError("unexpected original gradient color hook")
    gradient_cave = pe.get_offset_from_rva(bridge.GRADIENT_CAVE_ADDRESS - bridge.IMAGE_BASE)
    if source[gradient_cave:gradient_cave + len(bridge.GRADIENT_CODE)] != bytes(len(bridge.GRADIENT_CODE)):
        raise ValueError("expected empty gradient .rdata space is unavailable")
    selector = pe.get_offset_from_rva(bridge.GRADIENT_SELECTOR_ADDRESS - bridge.IMAGE_BASE)
    if source[selector:selector + 1] != b"\x00":
        raise ValueError("expected empty gradient selector byte is unavailable")
    return {
        "name": "styled-chat-format",
        "version": "0.3.0",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Rewrites native styled_chat entries to the custom colored "
                        "Name >> Text format while preserving the real look portrait; "
                        "keeps pebble-style names uncolored for the gradient and "
                        "renders empty-text gradient lines as a clean gradient line "
                        "without the channel icon; adds blue->cyan, sunset, emerald "
                        "and red->gold gradient palettes; also marks .rdata executable "
                        "for the shared .rdata stubs."),
        "patches": [
            {"name": "rdata-executable", "offset": rdata.get_file_offset() + 0x24,
             "original": struct.pack("<I", rdata.Characteristics),
             "patch": struct.pack("<I", rdata.Characteristics | 0x20000000)},
            {"name": "stub", "offset": cave,
             "original": source[cave:cave + len(bridge.STUB)],
             "patch": bridge.STUB},
            {"name": "stub-extra", "va": bridge.STUB_EXTRA_ADDRESS,
             "original": bytes(len(bridge._STUB_EXTRA)),
             "patch": bridge._STUB_EXTRA},
            {"name": "hook", "va": bridge.HOOK,
             "original": bridge.ORIGINAL,
             "patch": bridge.make_hook_jump()},
            {"name": "color-parse", "va": bridge.COLOR_PARSE_VA,
             "original": bridge.COLOR_PARSE_ORIGINAL,
             "patch": bridge.COLOR_PARSE_PATCH},
            {"name": "gradient-style-hook", "va": bridge.GRADIENT_STYLE_HOOK_VA,
             "original": bridge.GRADIENT_STYLE_HOOK_ORIGINAL,
             "patch": bridge.GRADIENT_STYLE_HOOK_PATCH},
            {"name": "gradient-color-hook", "va": bridge.GRADIENT_COLOR_HOOK_VA,
             "original": bridge.GRADIENT_COLOR_HOOK_ORIGINAL,
             "patch": bridge.GRADIENT_COLOR_HOOK_PATCH},
            {"name": "gradient-selector", "va": bridge.GRADIENT_SELECTOR_ADDRESS,
             "original": b"\x00", "patch": b"\x00"},
            {"name": "gradient-code", "va": bridge.GRADIENT_CAVE_ADDRESS,
             "original": bytes(len(bridge.GRADIENT_CODE)),
             "patch": bridge.GRADIENT_CODE},
        ],
    }


def online_list_style(source):
    """Package the Online-list donator-orange self-name style patch."""
    import pefile
    from . import online_list_style_1207 as bridge
    pe = pefile.PE(data=bytes(source), fast_load=True)
    checks = (
        (bridge.WRAPPER_VA, bridge.WRAPPER_ORIGINAL, "wrapper padding"),
        (bridge.CALL_VA, bridge.CALL_ORIGINAL, "Online-list call"),
        (bridge.MAIN_COLOR_VA, bridge.MAIN_COLOR_ORIGINAL, "plain main colour"),
        (bridge.SHADOW_COLOR_VA, bridge.SHADOW_COLOR_ORIGINAL, "plain shadow colour"),
        (bridge.GLOBALS_VA, bridge.GLOBALS_ORIGINAL, "colour globals padding"),
    )
    for va, original, label in checks:
        offset = pe.get_offset_from_rva(va - bridge.IMAGE_BASE)
        if source[offset:offset + len(original)] != original:
            raise ValueError(f"unexpected original {label} bytes")
    return {
        "name": "online-list-style",
        "version": "0.1.0",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Renders the viewer's own Online list name (style pebble) "
                        "in donator orange #FF8C00; remote players keep the default "
                        "yellow gold style."),
        "patches": [
            {"name": "wrapper", "va": bridge.WRAPPER_VA,
             "original": bridge.WRAPPER_ORIGINAL, "patch": bridge.WRAPPER},
            {"name": "call-hook", "va": bridge.CALL_VA,
             "original": bridge.CALL_ORIGINAL, "patch": bridge.make_call_patch()},
            {"name": "main-color", "va": bridge.MAIN_COLOR_VA,
             "original": bridge.MAIN_COLOR_ORIGINAL,
             "patch": bridge.MAIN_COLOR_PATCH},
            {"name": "shadow-color", "va": bridge.SHADOW_COLOR_VA,
             "original": bridge.SHADOW_COLOR_ORIGINAL,
             "patch": bridge.SHADOW_COLOR_PATCH},
            {"name": "color-globals", "va": bridge.GLOBALS_VA,
             "original": bridge.GLOBALS_ORIGINAL,
             "patch": bridge.make_globals_patch()},
        ],
    }


def chat_notice(source, rightclick=None):
    """Package the local colored chat-notice injection hook.

    The snowman right-click nop is enabled by default; set
    ``PEBBLE_CHAT_NOTICE_RIGHTCLICK=0`` to leave it out.
    """
    import pefile
    from . import chat_notice_1207 as bridge

    include_rightclick = bridge.rightclick_enabled() if rightclick is None else bool(rightclick)

    pe = pefile.PE(data=bytes(source), fast_load=True)
    reloc = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".reloc")
    old_size = reloc.Misc_VirtualSize
    spare = reloc.SizeOfRawData - old_size
    cave = reloc.PointerToRawData + old_size
    stub_address = bridge.IMAGE_BASE + reloc.VirtualAddress + old_size
    if stub_address != bridge.STUB_ADDRESS:
        raise ValueError("unexpected reloc padding address")
    stub = bridge.make_stub(stub_address)
    helper = bridge.make_helper()
    snowman = bridge.make_snowman()
    immune = bridge.make_immune_stub()
    rightclick = bridge.make_rightclick_stub() if include_rightclick else b""
    if len(stub) > spare:
        raise ValueError("chat-notice stub does not fit reloc padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty reloc padding is unavailable")
    helper_off = pe.get_offset_from_rva(bridge.HELPER_ADDRESS - bridge.IMAGE_BASE)
    snowman_off = pe.get_offset_from_rva(bridge.SNOWMAN_HANDLER - bridge.IMAGE_BASE)
    immune_off = pe.get_offset_from_rva(bridge.IMMUNE_STUB_ADDRESS - bridge.IMAGE_BASE)
    rightclick_off = pe.get_offset_from_rva(bridge.RIGHTCLICK_STUB_ADDRESS - bridge.IMAGE_BASE)
    if source[helper_off:helper_off + len(helper)] != bytes(len(helper)):
        raise ValueError("expected empty .rdata helper space is unavailable")
    if source[snowman_off:snowman_off + len(snowman)] != bytes(len(snowman)):
        raise ValueError("expected empty .rdata snowman space is unavailable")
    if source[immune_off:immune_off + len(immune)] != bytes(len(immune)):
        raise ValueError("expected empty .rdata immune stub space is unavailable")
    if include_rightclick and source[rightclick_off:rightclick_off + len(rightclick)] != bytes(len(rightclick)):
        raise ValueError("expected empty .rdata right-click stub space is unavailable")
    immune_hook = pe.get_offset_from_rva(bridge.IMMUNE_HOOK - bridge.IMAGE_BASE)
    if source[immune_hook:immune_hook + len(bridge.IMMUNE_ORIGINAL)] != bridge.IMMUNE_ORIGINAL:
        raise ValueError("unexpected original actor-hit call")
    rightclick_hook = pe.get_offset_from_rva(bridge.RIGHTCLICK_HOOK - bridge.IMAGE_BASE)
    if include_rightclick and source[rightclick_hook:rightclick_hook + len(bridge.RIGHTCLICK_ORIGINAL)] != bridge.RIGHTCLICK_ORIGINAL:
        raise ValueError("unexpected original right-click actor speech call")
    header = reloc.get_file_offset()
    return {
        "name": "chat-notice",
        "version": "0.2.8",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Intercepts marked error messages from the local server and "
                        "prints them through the client's local chat printer with the "
                        "requested color code instead of showing a red error; a second "
                        "marker spawns the wandering, damage-immune Hall snowman "
                        "villager actor with varied appearance; a third marker clears "
                        "the local mob vector for /killall. The right-click speech nop "
                        "skips speech/sound/dialogue for snowmen and is enabled by "
                        "default (PEBBLE_CHAT_NOTICE_RIGHTCLICK=0 disables it)."),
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
            {"name": "helper", "va": bridge.HELPER_ADDRESS,
             "original": bytes(len(helper)), "patch": helper},
            {"name": "snowman-handler", "va": bridge.SNOWMAN_HANDLER,
             "original": bytes(len(snowman)), "patch": snowman},
            {"name": "immune-stub", "va": bridge.IMMUNE_STUB_ADDRESS,
             "original": bytes(len(immune)), "patch": immune},
            {"name": "snowman-immune", "va": bridge.IMMUNE_HOOK,
             "original": bridge.IMMUNE_ORIGINAL,
             "patch": bridge.make_immune_jump()},
            *(({"name": "rightclick-stub", "va": bridge.RIGHTCLICK_STUB_ADDRESS,
                "original": bytes(len(rightclick)), "patch": rightclick},
               {"name": "snowman-rightclick-nop", "va": bridge.RIGHTCLICK_HOOK,
                "original": bridge.RIGHTCLICK_ORIGINAL,
                "patch": bridge.make_rightclick_jump()}) if include_rightclick else ()),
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
        "target_build": 2026121602,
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

    The 2026121602 client tracks the mirror capability at client+0x8568; /home
    checks the realm discriminant at client+0x8570.  The creative-unlocker
    package already NOPs the /visit dispatcher gate at 0x14006D8EF, so that site
    is deliberately not repeated here.  The 1207 offline-branch repeat check was
    merged into the single /tpa handler gate in 1602.
    """
    return {
        "name": "tpa-unlocker",
        "version": "1.2.0",
        "target_build": 2026121602,
        "target_sha256": unlock_1207.SOURCE_SHA256,
        "description": ("Bypasses the Magic Mirror capability gates for /tpa, the /tpa "
                        "send helper, the /visit helper, /home, and the friends-panel "
                        "mirror checks. Local effects only; the server still validates "
                        "teleports and joins."),
        "patches": [
            {"name": "tpa-mirror-gate", "va": 0x1400E655E,
             "original": bytes.fromhex("740a"), "patch": bytes.fromhex("9090")},
            {"name": "tpa-send-helper-mirror-gate", "va": 0x1400E6A72,
             "original": bytes.fromhex("7518"), "patch": bytes.fromhex("eb18")},
            {"name": "visit-helper-mirror-gate", "va": 0x1400E6C1D,
             "original": bytes.fromhex("80b968850000017522"),
             "patch": bytes.fromhex("909090909090909090")},
            {"name": "home-mirror-gate", "va": 0x14006E1F7,
             "original": bytes.fromhex("7419"), "patch": bytes.fromhex("eb19")},
            {"name": "friends-panel-mirror-flag", "va": 0x14036DDAE,
             "original": bytes.fromhex("0fb6ae68850000"),
             "patch": bytes.fromhex("bd010000009090")},
            {"name": "friends-panel-mirror-gate", "va": 0x1403717CB,
             "original": bytes.fromhex("80b96885000000"),
             "patch": bytes.fromhex("80b968850000ff")},
        ],
    }

def night_vision(source):
    """Package the automatic Hall Night Vision effect mod."""
    import pefile
    from . import night_vision_1602 as bridge

    pe = pefile.PE(data=bytes(source), fast_load=True)
    stub_off = pe.get_offset_from_rva(bridge.STUB_ADDRESS - bridge.IMAGE_BASE)
    if source[stub_off:stub_off + len(bridge.STUB)] != bytes(len(bridge.STUB)):
        raise ValueError("expected empty .data tail space is unavailable")
    hook_off = pe.get_offset_from_rva(bridge.HOOK - bridge.IMAGE_BASE)
    if source[hook_off:hook_off + len(bridge.HOOK_ORIGINAL)] != bridge.HOOK_ORIGINAL:
        raise ValueError("unexpected original night-vision hook instructions")
    max_off = pe.get_offset_from_rva(bridge.MAX_DURATION_VA - bridge.IMAGE_BASE)
    if source[max_off:max_off + 4] != bridge.MAX_DURATION_ORIGINAL:
        raise ValueError("unexpected effect duration constant")
    if source[bridge.DATA_CHARS_OFFSET:bridge.DATA_CHARS_OFFSET + 4] != bridge.DATA_CHARS_ORIGINAL:
        raise ValueError("unexpected .data characteristics")
    if source[bridge.BSS_VSIZE_OFFSET:bridge.BSS_VSIZE_OFFSET + 4] != bridge.BSS_VSIZE_ORIGINAL:
        raise ValueError("unexpected .bss VirtualSize")
    return {
        "name": "night-vision",
        "version": "1.0.0",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Gives Night Vision (effect id 4) in the Hall, refreshed "
                        "every ~30 s with a 60 s duration. Hooks the per-tick "
                        "player update at 0x1402d92b1, calls the client's "
                        "effect apply routine 0x1401ab430 twice, raises the "
                        "generic effect refresh ceiling from 8 s to 60 s, and "
                        "keeps its tick counter in extended .bss space. The "
                        "effect is applied immediately on entering the Hall "
                        "and does not run in Home/dimensions."),
        "patches": [
            {"name": "data-executable", "offset": bridge.DATA_CHARS_OFFSET,
             "original": bridge.DATA_CHARS_ORIGINAL,
             "patch": bridge.DATA_CHARS_PATCH},
            {"name": "bss-state-space", "offset": bridge.BSS_VSIZE_OFFSET,
             "original": bridge.BSS_VSIZE_ORIGINAL,
             "patch": bridge.BSS_VSIZE_PATCH},
            {"name": "max-effect-duration", "va": bridge.MAX_DURATION_VA,
             "original": bridge.MAX_DURATION_ORIGINAL,
             "patch": bridge.MAX_DURATION_PATCH},
            {"name": "stub", "va": bridge.STUB_ADDRESS,
             "original": bytes(len(bridge.STUB)), "patch": bridge.make_stub()},
            {"name": "hook", "va": bridge.HOOK,
             "original": bridge.HOOK_ORIGINAL,
             "patch": bridge.make_hook_jump()},
        ],
    }


def summon_1602(source):
    """Package the 1602 /summon (mob spawn + sim sync) hook."""
    import pefile
    from . import summon_1602 as bridge
    pe = pefile.PE(data=bytes(source), fast_load=True)
    table = bridge.make_table()
    cave = pe.get_offset_from_rva(bridge.STUB_ADDRESS - bridge.IMAGE_BASE)
    table_off = pe.get_offset_from_rva(bridge.TABLE_ADDRESS - bridge.IMAGE_BASE)
    if source[cave:cave + len(bridge.STUB)] != bytes(len(bridge.STUB)):
        raise ValueError("expected empty .rdata padding is unavailable")
    if source[table_off:table_off + len(table)] != bytes(len(table)):
        raise ValueError("expected empty .rdata table space is unavailable")
    hook = pe.get_offset_from_rva(bridge.HOOK - bridge.IMAGE_BASE)
    if source[hook:hook + len(bridge.ORIGINAL)] != bridge.ORIGINAL:
        raise ValueError("unexpected original chat hook instructions")
    return {
        "name": "summon-1602",
        "version": "0.2.0",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Implements /summon <mob> (via the .s prefix rewritten by "
                        "slash-prefix) and .s <mob> by spawning a mob into the 1602 "
                        "local simulation (0x140cd6670), or a critter/pig through "
                        "the 0x3b8 collection spawner (0x140c9ded0), and sending the "
                        "SUMMON_SYNC ping so the server promotes this client to mob "
                        "authority. Critter names: pig, skeleton, red_skeleton, "
                        "goblin, mage, goblin_mage, horse, deer."),
        "patches": [
            {"name": "stub", "va": bridge.STUB_ADDRESS,
             "original": bytes(len(bridge.STUB)), "patch": bridge.STUB},
            {"name": "name-table", "va": bridge.TABLE_ADDRESS,
             "original": bytes(len(table)), "patch": table},
            {"name": "hook", "va": bridge.HOOK,
             "original": bridge.ORIGINAL,
             "patch": bridge.make_hook_jump()},
        ],
    }


def default_mods(source, worldedit_routing="local"):
    """Return the default built-in clientside mod roster for 2026121602.

    `worldedit_routing` is "local" for our emulator (// WorldEdit is routed to
    dot commands) or "server" when playing through the proxy/official server
    (// lines are left untouched for the server's own WorldEdit).
    The old 1207 summon-unlocker is replaced by the 1602 `summon-1602` mod,
    which spawns mobs through the local simulation and sends the SUMMON_SYNC
    ping.  `.s item ...` still reaches the proxy's summon-item mirror.
    `full-illumination` is archived and no longer in the default roster; use
    `archived_mods(source)` or `--archived` to opt in.
    """
    return [
        creative_unlocker(),
        test_realm(),
        v_trigger(source),
        tp_command(source),
        god_mode(source),
        speed_command(source),
        slash_prefix(source, worldedit_routing),
        pose_motion(source),
        tpa_unlocker(),
        chat_channels(source),
        chat_notice(source),
        styled_chat_format(source),
        online_list_style(source),
        night_vision(source),
        summon_1602(source),
    ]


def archived_mods(source):
    """Return archived mods kept available but excluded from the default roster."""
    return [full_illumination(source)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "packages")
    parser.add_argument("--game", type=Path, default=None,
                        help="pristine 2026121602 Pebble.exe")
    parser.add_argument("--archived", action="store_true",
                        help="also export archived mods (not in the default roster)")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    game = args.game
    if game is None:
        from . import launcher
        game = launcher.DEFAULT_GAME
    if not game.is_file():
        raise SystemExit(f"Game executable not found: {game}")
    source = game.read_bytes()
    mods = default_mods(source)
    if args.archived:
        mods += archived_mods(source)
    for mod in mods:
        target = args.out / f"{mod['name']}.pbmod"
        if target.exists():
            raise SystemExit(f"{target} already exists; move it aside first")
        pbmod.write(target, mod)
        print(f"Wrote {target} ({len(mod['patches'])} patches)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

