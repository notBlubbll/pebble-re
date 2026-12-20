"""Build the clientside patch definitions and optionally export `.pbmod` files.

The launcher uses `default_mods(source)` directly in memory; `.pbmod` files are
an optional portable export format:

    python -m mods.clientside.src.build_pbmod --out <dir>
"""
import argparse
from pathlib import Path
import importlib.util
import os
import struct
import sys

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
    """Package the .tp / /tp coordinate bridge plus the player-name form."""
    from . import tp_bridge_1207 as bridge
    from . import tp_player_1207 as player

    code, data = player.make_player_stub(player.PLAYER_STUB_ADDRESS)
    if len(code) > player.PLAYER_STUB_LIMIT or len(data) > player.PLAYER_DATA_LIMIT:
        raise ValueError("tp player stub does not fit its reserved caves")
    hook = player.make_hook_jump()
    return {
        "name": "tp-command",
        "version": "0.3.0",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Intercepts .tp <x> <y> <z> and /tp <x> <y> <z> (and ~ "
                        "relative coordinates) on the chat submit path and calls the "
                        "client's local coordinate-teleport routine directly, with no "
                        "operator/state gate. The player-name form .tp <name> / /tp "
                        "<name> snaps to an online player's pose in the same realm "
                        "without a teleport request. The client then streams its new "
                        "pose upstream like normal movement."),
        "patches": [
            {"name": "stub", "va": bridge.STUB_ADDRESS,
             "original": bytes(len(bridge.STUB)), "patch": bridge.STUB},
            {"name": "player-stub", "va": player.PLAYER_STUB_ADDRESS,
             "original": bytes(len(code)), "patch": code},
            {"name": "player-data", "va": player.PLAYER_DATA_ADDRESS,
             "original": bytes(len(data)), "patch": data},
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
        "version": "0.6.7",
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
                        "spawn snap and becomes `.hub` for the proxy's Hall join "
                        "(swallowed with `Already in the Hub.` when already there), "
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
            {"name": "hub-trampoline", "va": bridge.TRAMPOLINE_ADDRESS,
             "original": bytes(len(bridge.TRAMPOLINE)), "patch": bridge.TRAMPOLINE},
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


def back_command(source):
    """Package the `.back` / `.kill` death-command stub."""
    from . import back_command_1207 as bridge

    code, data = bridge.make_stub(bridge.STUB_ADDRESS)
    if len(code) > bridge.STUB_LIMIT:
        raise ValueError("back-command code does not fit its reserved cave")
    if len(data) > bridge.DATA_LIMIT:
        raise ValueError("back-command data does not fit its reserved cave")
    return {
        "name": "back-command",
        "version": "0.1.0",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Adds `.back`/`/back` (return to the last death point when "
                        "still in the same realm) and `.kill`/`/kill` (die through "
                        "the client's own damage/death path, past god mode's entry "
                        "guard)."),
        "patches": [
            {"name": "stub", "va": bridge.STUB_ADDRESS,
             "original": bytes(len(code)), "patch": code},
            {"name": "data", "va": bridge.DATA_ADDRESS,
             "original": bytes(len(data)), "patch": data},
            {"name": "chat-hook", "va": bridge.CHAT_HOOK,
             "original": bridge.CHAT_ORIGINAL, "patch": bridge.make_hook_jump()},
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


def no_splash(source):
    """Package the startup splash-window hide patch."""
    from . import no_splash_1602 as bridge

    if source.count(bridge.SPLASH_STYLE_ORIGINAL) != 1:
        raise ValueError("unexpected splash window style bytes")
    return {
        "name": "no-splash",
        "version": "0.1.0",
        "target_build": 2026121602,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Hides the native 'Loading Pebble…' splash window by clearing "
                        "WS_VISIBLE on its CreateWindowExW style; the window, its thread, "
                        "message loop and teardown are kept intact."),
        "patches": [{
            "name": "hide-splash-window",
            "va": bridge.SPLASH_STYLE_VA,
            "original": bridge.SPLASH_STYLE_ORIGINAL,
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


EXTRA_ENV = "PEBBLE_EXTRA_MODS"
EXTRA_SUFFIXES = ("_1602.py", "_1207.py")
ZNW_DIR = "znw_pb-server"


def repo_root():
    """The pebble-re checkout root (this file is mods/clientside/src/...)."""
    return Path(__file__).resolve().parents[3]


def sibling_mods_root():
    """The user's sibling znw_pb-server checkout, next to this pebble-re clone."""
    return repo_root().parent / ZNW_DIR / "mods"


def submodule_mods_root():
    """The znw_pb-server git submodule checkout inside this pebble-re clone."""
    return repo_root() / "mods" / "znw" / "mods"


def _extra_entries(root):
    """Return ``[(entry_path, mod_name)]`` for one extra-mods root.

    One subdirectory holding exactly one ``*_1602.py`` / ``*_1207.py`` entry
    module is one mod (``mod_name`` is the directory name).  Loose entry files
    directly in the root are also accepted for convenience.  A subdirectory
    with several entry modules is ambiguous and rejected.
    """
    if not root.is_dir():
        return []
    entries = []
    for child in sorted(root.iterdir()):
        if child.is_dir():
            files = [path for path in sorted(child.iterdir())
                     if path.is_file() and path.name.endswith(EXTRA_SUFFIXES)]
            if len(files) > 1:
                raise ValueError(f"{child}: expected exactly one entry module "
                                 f"({', '.join(EXTRA_SUFFIXES)}), found "
                                 f"{', '.join(path.name for path in files)}")
            if files:
                entries.append((files[0], files[0].stem))
        elif child.is_file() and child.name.endswith(EXTRA_SUFFIXES):
            entries.append((child, child.stem))
    return entries


def extra_mod_sources(environ=None):
    """Return ``[(root, origin, entries)]`` in precedence order.

    ``PEBBLE_EXTRA_MODS`` (os.pathsep-separated roots) is highest priority,
    then the sibling znw_pb-server checkout, then the znw_pb-server submodule.
    An explicitly empty ``PEBBLE_EXTRA_MODS`` disables extra mods entirely.
    """
    env = os.environ if environ is None else environ
    roots = []
    if EXTRA_ENV in env:
        raw = env[EXTRA_ENV]
        if not raw.strip():
            return []
        for part in raw.split(os.pathsep):
            if part.strip():
                roots.append((Path(part), "PEBBLE_EXTRA_MODS"))
    else:
        roots.append((sibling_mods_root(), "znw_pb-server (sibling)"))
    roots.append((submodule_mods_root(), "znw_pb-server (submodule)"))
    return [(root, origin, _extra_entries(root)) for root, origin in roots]


def submodule_hint(environ=None):
    """One hint line when the znw_pb-server submodule checkout is empty, else None."""
    env = os.environ if environ is None else environ
    if EXTRA_ENV in env:
        return None
    checkout = repo_root() / "mods" / "znw"
    if checkout.is_dir() and not _extra_entries(checkout / "mods"):
        return ("znw_pb-server submodule not initialised - run: "
                "git submodule update --init mods/znw")
    return None


def load_extra_module(path):
    """Import one extra mod entry file under its stem name and return the module."""
    name = path.stem
    existing = sys.modules.get(name)
    if existing is not None and getattr(existing, "__file__", None):
        # First source wins: an entry module already imported under its stem
        # (another extras root, or a test importing it directly) is reused.
        return existing
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError(f"{path}: not a loadable Python module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def merge_superseded_patches(mods):
    """Drop an earlier extra-mod patch when a later one declares the same address.

    Two extra mods may target the same address with the same expected original
    bytes (a mod claims a marker-table slot another mod initialised).  A patch
    marked ``claim`` wins over unmarked ones whatever the load order; between
    unmarked patches (or between claims of different owners) the later-loaded
    patch wins.  Two claims for one address are an error: a slot has exactly
    one owner.
    """
    groups = {}
    for index, mod in enumerate(mods):
        for patch in mod["patches"]:
            key = (patch.get("va"), patch.get("offset"),
                   patch["original"], len(patch["patch"]))
            groups.setdefault(key, []).append(
                (index, mod["name"], patch["name"], bool(patch.get("claim"))))
    winners = {}
    for key, entries in groups.items():
        claims = [entry for entry in entries if entry[3]]
        if len(claims) > 1:
            raise ValueError(
                f"{key[0] if key[0] is not None else key[1]:#x} is claimed by "
                + " and ".join(f"{mod}/{name}" for _i, mod, name, _c in claims))
        winners[key] = (claims[0] if claims else entries[-1])[0]
    merged = []
    for index, mod in enumerate(mods):
        kept = [patch for patch in mod["patches"]
                if winners[(patch.get("va"), patch.get("offset"),
                            patch["original"], len(patch["patch"]))] == index]
        if kept:
            merged.append(dict(mod, patches=kept))
    return merged


def load_extra_mods(source, environ=None):
    """Load every extra mod for `source`; returns mod dicts with origin labels.

    Contract: each mod is one directory under an extra-mods root with exactly
    one ``*_1602.py`` / ``*_1207.py`` entry module defining
    ``mods(source) -> list[mod dict]`` (the same shape as the built-in roster
    entries).  Every mod directory of a root is on ``sys.path`` while that
    root loads, so an entry module can import sibling mods by stem.
    """
    loaded, seen = [], set()
    for root, origin, entries in extra_mod_sources(environ):
        directories = sorted({str(entry.parent.resolve()) for entry, _name in entries})
        added = [directory for directory in directories if directory not in sys.path]
        for directory in added:
            sys.path.insert(0, directory)
        try:
            for path, mod_name in entries:
                if path.stem in seen:
                    continue
                seen.add(path.stem)
                module = load_extra_module(path)
                build = getattr(module, "mods", None) or getattr(module, "extra_mod", None)
                if not callable(build):
                    raise ValueError(f"{path}: an extra mod must define mods(source) "
                                     f"(or extra_mod(source))")
                built = build(source)
                if isinstance(built, dict):
                    built = [built]
                for mod in built:
                    mod = dict(mod)
                    mod.setdefault("origin", origin)
                    mod.setdefault("module", mod_name)
                    loaded.append(mod)
        finally:
            for directory in added:
                sys.path.remove(directory)
    return merge_superseded_patches(loaded)


def default_mods(source, worldedit_routing="local", extra_mods=True, environ=None):
    """Return the default clientside mod roster for 2026121602.

    `worldedit_routing` is "local" for our emulator (// WorldEdit is routed to
    dot commands) or "server" when playing through the proxy/official server
    (// lines are left untouched for the server's own WorldEdit).
    The old 1207 summon-unlocker is replaced by the 1602 `summon-1602` mod,
    which spawns mobs through the local simulation and sends the SUMMON_SYNC
    ping.  `.s item ...` still reaches the proxy's summon-item mirror.
    `full-illumination` is archived and no longer in the default roster; use
    `archived_mods(source)` or `--archived` to opt in.

    Extra mods (see `load_extra_mods`) are appended after the built-in roster
    unless `extra_mods` is False or `PEBBLE_EXTRA_MODS` is explicitly empty.
    """
    mods = [
        creative_unlocker(),
        test_realm(),
        v_trigger(source),
        tp_command(source),
        god_mode(source),
        slash_prefix(source, worldedit_routing),
        pose_motion(source),
        tpa_unlocker(),
        chat_channels(source),
        styled_chat_format(source),
        summon_1602(source),
        back_command(source),
        no_splash(source),
    ]
    if extra_mods:
        mods += load_extra_mods(source, environ)
    return mods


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
    parser.add_argument("--no-extra-mods", action="store_true",
                        help="skip extra mods (znw_pb-server mods/ (mods/znw submodule) and PEBBLE_EXTRA_MODS)")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    game = args.game
    if game is None:
        from . import launcher
        game = launcher.DEFAULT_GAME
    if not game.is_file():
        raise SystemExit(f"Game executable not found: {game}")
    source = game.read_bytes()
    mods = default_mods(source, extra_mods=not args.no_extra_mods)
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

