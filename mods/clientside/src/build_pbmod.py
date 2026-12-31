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

from . import builds, pbmod, unlock_1207


def mod_table(module, build=None, source=None, mod=None):
    """The constant table a mod module declares for the target build.

    Returns ``None`` when the module has no table for that build: the loader
    then skips the mod instead of building it from another build's constants.
    """
    return builds.mod_table(module, builds.resolve(build, source, strict=False).id, mod)


def local_rows(bridge, target=None):
    """Patches claiming this mod's rows in slash-prefix's command table.

    A mod declares ``LOCAL_ROWS`` (``(row index, prefix, handler VA[, table
    address])``) in its own BUILDS table; slash-prefix owns the scan and the
    table cave, so the row patch is just data at a fixed address.  Rows are
    independent of mod order: slash-prefix never patches the table itself.

    The table address is the row's 4th element when given, else the
    slash-prefix table of ``target`` (the build being built), else the base
    build's table - never blindly the 1602 module default for a newer build.
    """
    rows = getattr(bridge, "LOCAL_ROWS", ())
    if not rows:
        return []
    from . import slash_prefix_1207 as slash

    table = None
    if target is not None:
        table = builds.mod_table(slash, target.id, "slash-prefix")
        if table is None:
            return []
    default_table = (table.LOCAL_TABLE_ADDRESS if table is not None
                     else slash.LOCAL_TABLE_ADDRESS)
    patches = []
    for row in rows:
        index, prefix, handler = row[:3]
        table_address = row[3] if len(row) > 3 else default_table
        row_address = table_address + index * slash.LOCAL_ROW_SIZE
        prefix = bytes(prefix).lower()
        patches.append({
            "name": "local-row-" + prefix.decode("ascii", "replace"),
            "va": row_address,
            "original": bytes(slash.LOCAL_ROW_SIZE),
            "patch": slash.make_local_row(index, prefix, handler, table_address),
        })
    return patches


def creative_unlocker(source=None, build=None):
    target = builds.resolve(build, source, strict=False)
    table = builds.mod_table(unlock_1207, target.id, "creative-unlocker")
    if table is None:
        return None
    return {
        "name": "creative-unlocker",
        "version": "1.3.0",
        "target_build": target.number,
        "target_sha256": table.SOURCE_SHA256,
        "description": ("Removes local command gates: operator block, /day /night /time "
                        "/weather, /visit mirror, and the rewritten creative-inventory "
                        "14-gate cluster plus its two hard-denied ids. Local effects only; "
                        "server permissions are unchanged."),
        "patches": [{"name": name, "va": va, "original": original, "patch": replacement}
                    for name, va, original, replacement in table.SCALAR_PATCHES],
    }


def test_realm(source=None, build=None):
    target = builds.resolve(build, source, strict=False)
    table = builds.mod_table(unlock_1207, target.id, "test-realm")
    if table is None:
        return None
    return {
        "name": "test-realm",
        "version": "0.2.0",
        "target_build": target.number,
        "target_sha256": table.SOURCE_SHA256,
        "description": ("Skips the /test owner gate so the client runs its local test "
                        "scenario. On 2301 the server-message dispatch also accepts "
                        "both PBTEST pong nonces (PBTEST\\x03 echo and PBTEST\\x04 "
                        "nonce+1) so the Test-world owner byte client+0xAF40 is set. "
                        "Unverified: the realm switch and its return path have not "
                        "been exercised in a real client."),
        "patches": [{"name": name, "va": va, "original": original, "patch": replacement}
                    for name, va, original, replacement in table.TEST_REALM_PATCHES],
    }


def v_trigger(source, build=None):
    """Package the /v trigger bridge in PE header slack."""
    import pefile
    from ...mitm.commands import v_bridge_1207 as module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(module, target.id)
    if bridge is None:
        return None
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
        "target_build": target.number,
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


def tp_command(source, build=None):
    """Package the .tp / /tp coordinate bridge plus the player-name form."""
    from . import tp_bridge_1207 as bridge_module
    from . import tp_player_1207 as player_module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(bridge_module, target.id)
    player = builds.mod_table(player_module, target.id)
    if bridge is None or player is None:
        return None
    code, data = player.make_player_stub(player.PLAYER_STUB_ADDRESS)
    if len(code) > player.PLAYER_STUB_LIMIT or len(data) > player.PLAYER_DATA_LIMIT:
        raise ValueError("tp player stub does not fit its reserved caves")
    hook = player.make_hook_jump()
    return {
        "name": "tp-command",
        "version": "0.3.0",
        "target_build": target.number,
        "target_sha256": bridge.SOURCE_SHA256,
                "description": ("Intercepts .tp <x> <y> <z> and /tp <x> <y> <z> (and ~ "
                        "relative coordinates) on the chat submit path and calls the "
                        "client's local coordinate-teleport routine directly, with no "
                        "operator/state gate. On 1602 the player-name form .tp <name> / "
                        "/tp <name> snaps to an online player's pose in the same realm "
                        "without a teleport request; on 2001 the client has no stable "
                        "remote pose store, so that form is forwarded to the server, "
                        "which owns every pose and resolves it same-realm only. The "
                        "client then streams its new pose upstream like normal movement."),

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


def god_mode(source, build=None):
    """Package the `.godmode` (alias `.god`) damage-immunity toggle, `.heal`, and damage hook."""
    from . import god_mode_1207 as module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(module, target.id)
    if bridge is None:
        return None
    import pefile
    pe = pefile.PE(data=bytes(source), fast_load=True)
    stub = bridge.make_stub(bridge.STUB_ADDRESS)
    patches = [
        {"name": "stub", "va": bridge.STUB_ADDRESS,
         "original": bytes(len(stub)), "patch": stub,
         **({"mapped": True} if target.id in ("2301", "2801") and _mapped_tail(pe, bridge.STUB_ADDRESS) else {})},
        {"name": "chat-hook", "va": bridge.CHAT_HOOK,
         "original": bridge.CHAT_ORIGINAL,
         "patch": bridge.make_chat_jump(bridge.STUB_ADDRESS)},
        {"name": "damage-hook", "va": bridge.DAMAGE_HOOK,
         "original": bridge.DAMAGE_ORIGINAL,
         "patch": bridge.make_damage_jump(bridge.STUB_ADDRESS)},
    ] + local_rows(bridge, target)
    return {
        "name": "god-mode",
        "version": "0.4.0",
        "target_build": target.number,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Adds `.godmode` (and `/godmode`, with `.god`/`/god` as aliases) "
                        "as a local toggle that makes the client's damage function return "
                        "immediately, preventing health loss and death while enabled, plus "
                        "`.heal` (and `/heal`) to set local health to max health without "
                        "dispatcher gates. Both chat lines are consumed locally and print a "
                        "notice."),
        "patches": patches,
    }




def _mapped_tail(pe, va):
    """True when a VA lies in a section's mapped zero tail (past its raw data)."""
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    for section in pe.sections:
        mapped = max(section.SizeOfRawData,
                     (section.Misc_VirtualSize + 0xFFF) & ~0xFFF)
        if section.VirtualAddress <= rva < section.VirtualAddress + mapped:
            return rva >= section.VirtualAddress + section.SizeOfRawData
    return False


def _past_raw(pe, va, size):
    """True when ``[va, va + size)`` reaches past its section's raw data.

    The bytes past the raw end exist only in memory (the loader maps the
    section's last page up to the page boundary), so a patch that covers them
    cannot be checked - or written - in the file.
    """
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    for section in pe.sections:
        mapped = max(section.SizeOfRawData,
                     (section.Misc_VirtualSize + 0xFFF) & ~0xFFF)
        if section.VirtualAddress <= rva < section.VirtualAddress + mapped:
            return rva + size > section.VirtualAddress + section.SizeOfRawData
    return False


def slash_prefix(source, worldedit_routing="local", build=None):
    """Package the `/` custom-command prefix hook, `/spawn` and Hall spawn helper."""
    import pefile
    from . import slash_prefix_1207 as module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(module, target.id, "slash-prefix")
    if bridge is None:
        return None
    if worldedit_routing not in bridge.ROUTINGS:
        raise ValueError(f"unknown WorldEdit routing: {worldedit_routing!r}")
    pe = pefile.PE(data=bytes(source), fast_load=True)
    xdata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".xdata")
    idata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".idata")
    rsrc = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".rsrc")
    pdata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".pdata")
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
    # 2801 leaves only 0x1C file-backed bytes of `.xdata`; the main stub
    # continues into the mapped page tail of the `xdata_padding` cave family
    # (0x21C usable), so it is written by VA in memory mode only.
    xstub_mapped = False
    if target.id == "2801":
        from . import caves
        family = caves.cave("2801", "xdata_padding")
        if family.va != bridge.STUB_ADDRESS or len(stub) > family.size:
            raise ValueError("2801 slash-prefix stub is not inside the xdata_padding cave")
        xstub_mapped = len(stub) > xspare
    helper_patches = []
    if isinstance(helper, (list, tuple)):
        helper_patches = [
            {"name": f"spawn-helper-{index}", "va": va,
             "original": bytes(len(blob)), "patch": blob,
             **({"mapped": True} if target.id in ("2301", "2801") and _past_raw(pe, va, len(blob)) else {})}
            for index, (va, blob) in enumerate(helper)]
    elif len(helper) != bridge.HELPER_SIZE:
        raise ValueError("unexpected spawn helper size")
    else:
        helper_patches = [{"name": "spawn-helper", "va": bridge.HELPER_ADDRESS,
                           "original": bytes(len(helper)), "patch": helper}]
    if len(stub) > xspare and not xstub_mapped:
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
    extra_patches = []
    if target.id in ("2001", "2103", "2301", "2801"):
        scan = bridge.LOCAL_SCAN
        # A slot in a section's mapped zero tail has no file bytes: pbmod only
        # accepts it in memory mode when the patch is flagged `mapped` (2301's
        # .pdata spare is 0x70 file-backed, the rest is the mapped page tail;
        # 2801 keeps the same scheme).
        scan_mapped = _mapped_tail(pe, bridge.LOCAL_SCAN_ADDRESS)
        miss_mapped = _mapped_tail(pe, bridge.MISS_ROUTER_ADDRESS)
        if target.id == "2801":
            # 2801's `.pdata` spare is 0x30 file-backed bytes at the scan
            # site; a row that reaches past the raw data lives in the mapped
            # page tail and is a memory-mode patch.
            scan_mapped = (scan_mapped
                           or _past_raw(pe, bridge.LOCAL_SCAN_ADDRESS, len(bridge.LOCAL_SCAN)))
            miss_mapped = (miss_mapped
                           or _past_raw(pe, bridge.MISS_ROUTER_ADDRESS, len(bridge.MISS_ROUTER)))
        if not scan_mapped:
            scan_offset = pe.get_offset_from_rva(bridge.LOCAL_SCAN_ADDRESS - bridge.IMAGE_BASE)
            if source[scan_offset:scan_offset + len(scan)] != bytes(len(scan)):
                raise ValueError("expected empty .pdata padding is unavailable "
                                 "for the local-command scan")
        table_offset = pe.get_offset_from_rva(bridge.LOCAL_TABLE_ADDRESS - bridge.IMAGE_BASE)
        table_size = bridge.LOCAL_ROW_SIZE * bridge.LOCAL_TABLE_ROWS
        if source[table_offset:table_offset + table_size] != bytes(table_size):
            raise ValueError("expected empty .rdata padding is unavailable "
                             "for the local-command table")
        extra_patches = [
            {"name": "pdata-executable", "offset": pdata.get_file_offset() + 0x24,
             "original": struct.pack("<I", pdata.Characteristics),
             "patch": struct.pack("<I", pdata.Characteristics | 0x20000000)},
            {"name": "local-command-scan", "va": bridge.LOCAL_SCAN_ADDRESS,
             "original": bytes(len(scan)), "patch": scan,
             **({"mapped": True} if target.id in ("2301", "2801") and scan_mapped else {})},
            {"name": "local-miss-router", "va": bridge.MISS_ROUTER_ADDRESS,
             "original": bytes(len(bridge.MISS_ROUTER)), "patch": bridge.MISS_ROUTER,
             **({"mapped": True} if target.id in ("2301", "2801") and miss_mapped else {})},
            {"name": "local-command-router", "va": bridge.SHARED_ROUTER_ADDRESS,
             "original": bytes(len(bridge.SHARED_ROUTER)), "patch": bridge.SHARED_ROUTER,
             **({"mapped": True} if target.id in ("2301", "2801")
                and _mapped_tail(pe, bridge.SHARED_ROUTER_ADDRESS) else {})},
            {"name": "chat-route-stub", "va": bridge.ROUTE_STUB_ADDRESS,
             "original": bytes(len(bridge.ROUTE_STUB)), "patch": bridge.ROUTE_STUB,
             **({"mapped": True} if target.id in ("2301", "2801")
                and _mapped_tail(pe, bridge.ROUTE_STUB_ADDRESS) else {})},
            {"name": "chat-route-hook", "va": bridge.ROUTE_HOOK,
             "original": bridge.ROUTE_ORIGINAL, "patch": bridge.ROUTE_HOOK_JUMP},
            {"name": "decline-mark-stub", "va": bridge.DECLINE_MARK_STUB_ADDRESS,
             "original": bytes(len(bridge.DECLINE_MARK_STUB)),
             "patch": bridge.DECLINE_MARK_STUB},
            {"name": "decline-mark-hook", "va": bridge.DECLINE_MARK_HOOK,
             "original": bridge.DECLINE_MARK_ORIGINAL,
             "patch": bridge.DECLINE_MARK_JUMP},
            {"name": "decline-call-stub", "va": bridge.DECLINE_CALL_STUB_ADDRESS,
             "original": bytes(len(bridge.DECLINE_CALL_STUB)),
             "patch": bridge.DECLINE_CALL_STUB},
            {"name": "decline-call-hook", "va": bridge.DECLINE_CALL_HOOK,
             "original": bridge.DECLINE_CALL_ORIGINAL,
             "patch": bridge.DECLINE_CALL_JUMP},
            {"name": "dispatch-decline-stub", "va": bridge.DISPATCH_STUB_ADDRESS,
             "original": bytes(len(bridge.DISPATCH_STUB)),
             "patch": bridge.DISPATCH_STUB},
            {"name": "dispatch-decline-hook", "va": bridge.DISPATCH_HOOK,
             "original": bridge.DISPATCH_ORIGINAL,
             "patch": bridge.DISPATCH_JUMP},
        ]
    return {
        "name": "slash-prefix",
        "version": "0.6.9",
        "target_build": target.number,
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
                        "left untouched for the server's WorldEdit. On 2001 the "
                        "chat-submit input routing is widened so lines typed in the "
                        "normal chat box that start with `.` enter the same command "
                        "chain as `/` lines (they used to bypass it entirely)."),
        "patches": [
            {"name": "map-xdata-padding", "offset": xdata.get_file_offset() + 8,
             "original": struct.pack("<I", xdata.Misc_VirtualSize),
             "patch": struct.pack("<I", xdata.SizeOfRawData)},
            {"name": "xdata-executable", "offset": xdata.get_file_offset() + 0x24,
             "original": struct.pack("<I", xdata.Characteristics),
             "patch": struct.pack("<I", xdata.Characteristics | 0x20000000)},
            ({"name": "stub", "va": bridge.STUB_ADDRESS,
              "original": bytes(len(stub)), "patch": stub, "mapped": True}
             if xstub_mapped else
             {"name": "stub", "offset": xcave,
              "original": source[xcave:xcave + len(stub)],
              "patch": stub}),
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
            *extra_patches,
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
            *helper_patches,
            {"name": "tick-hook", "va": bridge.TICK_HOOK,
             "original": bridge.TICK_ORIGINAL,
             "patch": bridge.make_tick_jump()},
            {"name": "hook", "va": bridge.HOOK,
             "original": bridge.ORIGINAL,
             "patch": bridge.make_hook_jump()},
        ],
    }


def back_command(source, build=None):
    """Package the `.back` / `.kill` death-command stub."""
    from . import back_command_1207 as module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(module, target.id)
    if bridge is None:
        return None
    code, data = bridge.make_stub(bridge.STUB_ADDRESS)
    if len(code) > bridge.STUB_LIMIT:
        raise ValueError("back-command code does not fit its reserved cave")
    if len(data) > bridge.DATA_LIMIT:
        raise ValueError("back-command data does not fit its reserved cave")
    return {
        "name": "back-command",
        "version": "0.1.0",
        "target_build": target.number,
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
        ] + local_rows(bridge, target),
    }


def chat_channels(source, build=None):
    """Package the channel-aware chat send branch patch."""
    from . import chat_channels_1207 as module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(module, target.id)
    if bridge is None:
        return None
    if source.count(bridge.CHAT_BRANCH_ORIGINAL) < 1:
        raise ValueError("unexpected chat send branch bytes")
    return {
        "name": "chat-channels",
        "version": "0.1.0",
        "target_build": target.number,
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


def no_splash(source, build=None):
    """Package the startup splash-window hide patch."""
    from . import no_splash_1602 as module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(module, target.id)
    if bridge is None:
        return None
    if source.count(bridge.SPLASH_STYLE_ORIGINAL) != 1:
        raise ValueError("unexpected splash window style bytes")
    return {
        "name": "no-splash",
        "version": "0.1.0",
        "target_build": target.number,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Hides the native 'Loading Pebble…' splash window by clearing "
                        "WS_VISIBLE on its CreateWindowExW style; the window, its thread, "
                        "message loop and teardown are kept intact."),
        "patches": [{
            "name": "hide-splash-window",
            "va": bridge.SPLASH_STYLE_VA,
            "original": bridge.SPLASH_STYLE_ORIGINAL,
            "patch": bridge.make_patch(bridge),
        }],
    }


def auto_reconnect(source, build=None):
    """Package the never-expire patches of the client's automatic reconnect."""
    from . import auto_reconnect_1207 as module

    target = builds.resolve(build, source, strict=False)
    if target.id not in getattr(module, "BUILDS", {}):
        return None
    bridge = builds.mod_table(module, target.id)
    if bridge is None:
        return None
    patches = []
    contexts = bridge.UNIQUE_CONTEXTS
    for name, va, original, replacement in bridge.SCALAR_PATCHES:
        context = contexts[name]
        # The two patched bytes are not unique in the exe; the instruction
        # they end must be, and the launcher verifies the bytes at `va` itself.
        if source.count(context) != 1 or not context.endswith(original):
            raise ValueError(f"unexpected reconnect check bytes at {name}")
        patches.append({"name": name, "va": va, "original": original,
                        "patch": replacement})
    return {
        "name": "auto-reconnect",
        "version": "0.1.0",
        "target_build": target.number,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": ("Never lets a session expire: the client's automatic reconnect "
                        "(backoff 0/0.5/1/2/3 s, then every 5 s) no longer stops 59 s after "
                        "its welcome and a dropped connection no longer ends on 'Lost "
                        "connection to the server.' while the token is kept."),
        "patches": patches,
    }


def full_illumination(source, build=None):
    """Package the archived embedded terrain shader full-illumination patch."""
    from ..archive import full_illumination_1207 as module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(module, target.id)
    if bridge is None:
        return None
    if source.count(bridge.CURVE_ORIGINAL) != 1:
        raise ValueError("expected exactly one embedded shader curve function")
    return {
        "name": "full-illumination",
        "version": "0.1.0",
        "target_build": target.number,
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


def styled_chat_format(source, build=None):
    """Package the native styled_chat custom-format hook."""
    import pefile
    from . import styled_chat_1207 as module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(module, target.id)
    if bridge is None:
        return None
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
    # The from-name cap of the chat arms (2301 only; see the module's table).
    name_limit_patches = []
    for index, (va, original, patch) in enumerate(getattr(bridge, "NAME_LIMIT_PATCHES", ())):
        site = pe.get_offset_from_rva(va - bridge.IMAGE_BASE)
        if source[site:site + len(original)] != original:
            raise ValueError(f"unexpected original from-name cap store at {va:#x}")
        name_limit_patches.append({"name": f"name-limit-{index + 1}", "va": va,
                                   "original": original, "patch": patch})
    printer_patches = []
    printer = getattr(bridge, "PRINTER_COPY_HOOK", None)
    if printer is not None:
        copy = pe.get_offset_from_rva(printer - bridge.IMAGE_BASE)
        if source[copy:copy + len(bridge.PRINTER_COPY_ORIGINAL)] != bridge.PRINTER_COPY_ORIGINAL:
            raise ValueError("unexpected original printer entry copy")
        tramp = pe.get_offset_from_rva(bridge.PRINTER_TRAMPOLINE_ADDRESS - bridge.IMAGE_BASE)
        if source[tramp:tramp + len(bridge.PRINTER_TRAMPOLINE)] != bytes(len(bridge.PRINTER_TRAMPOLINE)):
            raise ValueError("expected empty printer trampoline space is unavailable")
        printer_patches = [
            {"name": "printer-plain-style", "va": printer,
             "original": bridge.PRINTER_COPY_ORIGINAL, "patch": bridge.PRINTER_COPY_PATCH},
            {"name": "printer-trampoline", "va": bridge.PRINTER_TRAMPOLINE_ADDRESS,
             "original": bytes(len(bridge.PRINTER_TRAMPOLINE)),
             "patch": bridge.PRINTER_TRAMPOLINE},
        ]
    return {
        "name": "styled-chat-format",
        "version": "0.3.0",
        "target_build": target.number,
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
            *name_limit_patches,
            *printer_patches,
        ],
    }






def pose_motion(source, build=None):
    """Package the always-send-pose_motion branch patch."""
    from . import pose_motion_1207 as module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(module, target.id)
    if bridge is None:
        return None
    if source.count(bridge.POSE_MOTION_BRANCH_ORIGINAL) < 1:
        raise ValueError("unexpected pose-motion branch bytes")
    return {
        "name": "pose-motion",
        "version": "0.1.0",
        "target_build": target.number,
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


def tpa_unlocker(source=None, build=None):
    """Package the Magic Mirror capability gates used by /tpa, /visit and /home.

    The 2026121602 client tracks the mirror capability at client+0x8568; /home
    checks the realm discriminant at client+0x8570.  The creative-unlocker
    package already NOPs the /visit dispatcher gate at 0x14006D8EF, so that site
    is deliberately not repeated here.  The 1207 offline-branch repeat check was
    merged into the single /tpa handler gate in 1602.
    """
    target = builds.resolve(build, source, strict=False)
    table = builds.mod_table(unlock_1207, target.id, "tpa-unlocker")
    if table is None:
        return None
    return {
        "name": "tpa-unlocker",
        "version": "1.2.0",
        "target_build": target.number,
        "target_sha256": table.SOURCE_SHA256,
        "description": ("Bypasses the Magic Mirror capability gates for /tpa, the /tpa "
                        "send helper, the /visit helper, /home, and the friends-panel "
                        "mirror checks. Local effects only; the server still validates "
                        "teleports and joins."),
        "patches": [
            {"name": name, "va": va, "original": original, "patch": replacement}
            for name, va, original, replacement in table.TPA_PATCHES
        ],
    }



def summon_1602(source, build=None):
    """Package the /summon (mob spawn + sim sync) hook for 1602 and 2001."""
    import pefile
    from . import summon_1602 as module

    target = builds.resolve(build, source, strict=False)
    bridge = builds.mod_table(module, target.id)
    if bridge is None:
        return None
    pe = pefile.PE(data=bytes(source), fast_load=True)
    table = bridge.make_table()
    cave = pe.get_offset_from_rva(bridge.STUB_ADDRESS - bridge.IMAGE_BASE)
    table_off = pe.get_offset_from_rva(bridge.TABLE_ADDRESS - bridge.IMAGE_BASE)
    if source[cave:cave + len(bridge.STUB)] != bytes(len(bridge.STUB)):
        raise ValueError("expected empty .rdata padding is unavailable")
    if source[table_off:table_off + len(table)] != bytes(len(table)):
        raise ValueError("expected empty .rdata table space is unavailable")
    patches = [
        {"name": "stub", "va": bridge.STUB_ADDRESS,
         "original": bytes(len(bridge.STUB)), "patch": bridge.STUB},
        {"name": "name-table", "va": bridge.TABLE_ADDRESS,
         "original": bytes(len(table)), "patch": table},
    ]
    if target.id in ("2001", "2103", "2301", "2801"):
        # No hook patch: slash-prefix's local-command table owns the entry and
        # this mod claims its rows (see local_rows).
        patches += local_rows(bridge, target)
        description = (
            "Implements /summon <mob> and /s <mob> (and .summon/.s once dot "
            "lines reach the local command chain) by spawning a mob into the "
            "2001 local simulation (0x140abbf00, container client+0x4c0, "
            "registry client+0xfbf0) and sending the SUMMON_SYNC ping "
            "(discriminant 0x69) so the server promotes this client to mob "
            "authority. Command rows are claimed in slash-prefix's 2001 "
            "local-command table. The critter collection has no located 2001 "
            "spawner yet, so critter names fall through.")
    else:
        hook = pe.get_offset_from_rva(bridge.HOOK - bridge.IMAGE_BASE)
        if source[hook:hook + len(bridge.ORIGINAL)] != bridge.ORIGINAL:
            raise ValueError("unexpected original chat hook instructions")
        patches.append({"name": "hook", "va": bridge.HOOK,
                        "original": bridge.ORIGINAL,
                        "patch": bridge.make_hook_jump()})
        description = (
            "Implements /summon <mob> (via the .s prefix rewritten by "
            "slash-prefix) and .s <mob> by spawning a mob into the 1602 "
            "local simulation (0x140cd6670), or a critter/pig through "
            "the 0x3b8 collection spawner (0x140c9ded0), and sending the "
            "SUMMON_SYNC ping so the server promotes this client to mob "
            "authority. Critter names: pig, skeleton, red_skeleton, "
            "goblin, mage, goblin_mage, horse, deer.")
    return {
        "name": "summon-1602",
        "version": "0.3.0",
        "target_build": target.number,
        "target_sha256": bridge.SOURCE_SHA256,
        "description": description,
        "patches": patches,
    }


EXTRA_ENV = "PEBBLE_EXTRA_MODS"
EXTRA_SUFFIXES = ("_1602.py", "_1207.py", "_2001.py")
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

    Build filtering happens first (``default_mods`` / ``load_extra_mods`` drop
    mods that declare no table for the target build), so a claim never
    competes with another build's patch for the same address.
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


def load_extra_mods(source, environ=None, build=None, on_skip=None):
    """Load every extra mod for `source`; returns mod dicts with origin labels.

    Contract: each mod is one directory under an extra-mods root with exactly
    one ``*_1602.py`` / ``*_1207.py`` / ``*_2001.py`` entry module defining
    ``mods(source) -> list[mod dict]`` (the same shape as the built-in roster
    entries).  Every mod directory of a root is on ``sys.path`` while that
    root loads, so an entry module can import sibling mods by stem.

    An entry module declares the builds it serves with ``BUILD`` (one id) or
    ``BUILD_IDS``; without a declaration the filename suffix decides
    (``builds.ENTRY_SUFFIXES``).  A mod with no table for the target build is
    skipped with one line, never built from another build's constants.
    """
    target = builds.resolve(build, source, environ, strict=False)

    def skip(name):
        if on_skip is not None:
            on_skip(name, target.id)
        else:
            print(f"skipped {name}: no table for build {target.id}")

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
                if target.id not in builds.entry_builds(module, path):
                    skip(mod_name)
                    continue
                build_mod = getattr(module, "mods", None) or getattr(module, "extra_mod", None)
                if not callable(build_mod):
                    raise ValueError(f"{path}: an extra mod must define mods(source) "
                                     f"(or extra_mod(source))")
                built = build_mod(source)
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


def default_mods(source, worldedit_routing="local", extra_mods=True, environ=None,
                 build=None, on_skip=None):
    """Return the default clientside mod roster for the target build.

    The target build is ``build`` (an id, a build number or a `builds.Build`),
    else the ``PEBBLE_BUILD`` environment override, else identified from
    `source` by its SHA-256.  Each roster entry declares its own per-build
    table; a mod with no table for this build is skipped (``on_skip(name,
    build_id)``, printed by default) so a partially ported roster still builds.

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
    target = builds.resolve(build, source, environ, strict=False)

    def skip(name):
        if on_skip is not None:
            on_skip(name, target.id)
        else:
            print(f"skipped {name}: no table for build {target.id}")

    roster = [
        ("creative-unlocker", creative_unlocker, {}),
        ("test-realm", test_realm, {}),
        ("v-trigger", v_trigger, {}),
        ("tp-command", tp_command, {}),
        ("god-mode", god_mode, {}),
        ("slash-prefix", slash_prefix, {"worldedit_routing": worldedit_routing}),
        ("pose-motion", pose_motion, {}),
        ("tpa-unlocker", tpa_unlocker, {}),
        ("chat-channels", chat_channels, {}),
        ("styled-chat-format", styled_chat_format, {}),
        ("summon-1602", summon_1602, {}),
        ("back-command", back_command, {}),
        ("no-splash", no_splash, {}),
        ("auto-reconnect", auto_reconnect, {}),
    ]
    mods = []
    for name, builder, options in roster:
        mod = builder(source, build=target, **options)
        if mod is None:
            skip(name)
            continue
        mod["target_build"] = target.number
        mods.append(mod)
    if extra_mods:
        mods += load_extra_mods(source, environ, build=target, on_skip=on_skip)
    # Testing only: ``PEBBLE_SKIP_MODS`` (comma-separated mod names) leaves
    # mods out of the roster, to bisect a live problem on a new build.
    import os
    env = os.environ if environ is None else environ
    excluded = {name.strip() for name in env.get("PEBBLE_SKIP_MODS", "").split(",")
                if name.strip()}
    if excluded:
        kept = []
        for mod in mods:
            if mod.get("name") in excluded:
                print(f"skipped {mod['name']}: excluded by PEBBLE_SKIP_MODS")
                continue
            kept.append(mod)
        mods = kept
    return mods


def archived_mods(source, build=None):
    """Return archived mods kept available but excluded from the default roster."""
    return [mod for mod in [full_illumination(source, build=build)] if mod]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "packages")
    parser.add_argument("--game", type=Path, default=None,
                        help="pristine 2026121602 Pebble.exe")
    parser.add_argument("--archived", action="store_true",
                        help="also export archived mods (not in the default roster)")
    parser.add_argument("--no-extra-mods", action="store_true",
                        help="skip extra mods (znw_pb-server mods/ (mods/znw submodule) and PEBBLE_EXTRA_MODS)")
    parser.add_argument("--build", default=None, choices=builds.ids(),
                        help="testing only: force the target build id instead of "
                             "identifying --game by its SHA-256")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    game = args.game
    if game is None:
        from . import launcher
        game = launcher.DEFAULT_GAME
    if not game.is_file():
        raise SystemExit(f"Game executable not found: {game}")
    source = game.read_bytes()
    builds.resolve(args.build, source)   # a clear error for an unrecognized exe
    mods = default_mods(source, extra_mods=not args.no_extra_mods, build=args.build)
    if args.archived:
        mods += archived_mods(source, build=args.build)
    for mod in mods:
        target = args.out / f"{mod['name']}.pbmod"
        if target.exists():
            raise SystemExit(f"{target} already exists; move it aside first")
        pbmod.write(target, mod)
        print(f"Wrote {target} ({len(mod['patches'])} patches)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

