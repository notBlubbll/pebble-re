"""The per-build cave map: where the mod plan may place code and data.

A cave is free space the patches overwrite.  This module is the one place that
records, per build, every cave family the plan allocates from, its VA, its
usable size, the section it lives in and the mod slots it hosts (offset and
size relative to the cave VA).  Port agents keep the same relative order and
adjacency between slots, so a stub's internal ``rel32`` fields stay meaningful.

Rules a cave must satisfy (checked by ``_re/test_builds.py`` when the build's
exe is available):

* the whole range is mapped by the exe (file-backed bytes, a mapped zero tail,
  or a mapped zero section such as ``.bss``) and reads as zero in the pristine
  image;
* no base relocation targets it and no pointer-sized value in the image points
  into it (``_re/build_drift.py`` and the drift report carry the evidence);
* it is not covered by ``.pdata``;
* two caves of one build never overlap.

A ``status`` of ``proposed`` means a 1602 family was mapped to a 2001 candidate
by size/position/zero-run evidence only: a port agent must confirm it at
runtime before relying on it.  ``RUNTIME_VERIFIED`` records that confirmation
(the whole range read zero from a live client at several moments); the file
checks are necessary but not sufficient - a run can start inside a relocated
pointer whose tail bytes are zero in the file but not in memory.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import builds


@dataclass(frozen=True)
class Slot:
    """One mod patch placed at ``cave.va + offset``."""

    mod: str
    patch: str
    offset: int
    size: int


@dataclass(frozen=True)
class Cave:
    """One cave family of one build."""

    name: str
    va: int
    size: int
    section: str
    slots: tuple = field(default=())
    status: str = "confirmed"          # confirmed | proposed
    note: str = ""


def _slots(*entries):
    return tuple(Slot(*entry) for entry in entries)


CAVES = {
    # ------------------------------------------------------------------ #
    # 1602 - the pinned build the roster ships against today.
    # ------------------------------------------------------------------ #
    "1602": {
        "header_slack": Cave(
            "header_slack", 0x140000318, 0xE8, ".headers",
            _slots(("v-trigger", "stub", 0, 0x66)),
            note="zero PE header slack before SizeOfHeaders 0x400"),
        "text_padding": Cave(
            "text_padding", 0x1422A3F70, 0x90, ".text",
            _slots(("hub-online-list-style", "wrapper", 0, 0x62)),
            note=".text VA + VirtualSize, raw size 0x22A3000"),
        "data_padding": Cave(
            "data_padding", 0x14233B3B0, 0x50, ".data",
            _slots(("hub-online-list-style", "color-globals", 0, 0x8),
                   ("hub-night-vision", "stub", 0x8, 0x47),
                   ("styled-chat-format", "gradient-selector", 0x4F, 0x1)),
            note=".data VA + VirtualSize"),
        "rdata_block": Cave(
            "rdata_block", 0x14262DEC9, 0x757, ".rdata",
            _slots(("styled-chat-format", "stub", 0x37, 0x220),
                   ("summon-1602", "stub", 0x257, 0x1CD),
                   ("styled-chat-format", "stub-extra", 0x427, 0x102),
                   ("chat-notice", "helper", 0x577, 0x65),
                   ("hub-snowman", "rightclick-stub", 0x5DD, 0x3C),
                   ("hub-snowman", "snowman-handler", 0x637, 0xCA),
                   ("hub-snowman", "immune-stub", 0x707, 0x23)),
            note="largest .rdata zero run; the 1602 slots are packed in roster order"),
        "rdata_markers": Cave(
            "rdata_markers", 0x14262E818, 0x120, ".rdata",
            _slots(("hub-snowman", "marker-10", 0x0, 0x8),
                   ("hub-potlings", "marker-11", 0x8, 0x8),
                   ("hub-potlings", "marker-12", 0x10, 0x8),
                   ("chat-notice", "marker-ret-stub", 0x80, 0x1),
                   ("hub-snowman", "snowman-gate", 0x88, 0x40)),
            note="128-byte marker table at +0, shared ret at +0x80, Hall gate at +0x88"),
        "rdata_gradient": Cave(
            "rdata_gradient", 0x14278ED7F, 0x501, ".rdata",
            _slots(("styled-chat-format", "gradient-code", 0, 0x2B9))),
        "rdata_tp_player_stub": Cave(
            "rdata_tp_player_stub", 0x1428ACB33, 0x303, ".rdata",
            _slots(("tp-command", "player-stub", 0, 0x2FB))),
        "rdata_potlings": Cave(
            "rdata_potlings", 0x1428ACE38, 0x3CC, ".rdata",
            _slots(("hub-potlings", "stub", 0, 0x39A)),
            note="starts 2 bytes after rdata_tp_player_stub ends"),
        "rdata_back_stub": Cave(
            "rdata_back_stub", 0x1427B5275, 0x303, ".rdata",
            _slots(("back-command", "stub", 0x3, 0x2C5))),
        "rdata_back_data": Cave(
            "rdata_back_data", 0x1427B58DD, 0x2DB, ".rdata",
            _slots(("back-command", "data", 0x3, 0x9E))),
        "rdata_tp_player_data": Cave(
            "rdata_tp_player_data", 0x1427B564D, 0x24B, ".rdata",
            _slots(("tp-command", "player-data", 0x3, 0x89))),
        "rdata_summon_table": Cave(
            "rdata_summon_table", 0x14266A3B5, 0x1F3, ".rdata",
            _slots(("summon-1602", "name-table", 0xB, 0x175))),
        "pdata_padding": Cave(
            "pdata_padding", 0x1429A25CC, 0x34, ".pdata"),
        "rdata_padding": Cave(
            "rdata_padding", 0x1429105B0, 0x50, ".rdata"),
        "xdata_padding": Cave(
            "xdata_padding", 0x142B5E640, 0x1C0, ".xdata",
            _slots(("slash-prefix", "stub", 0, 0x19B)),
            note=".xdata VA + VirtualSize; the section header is raised to RawSize"),
        "bss_head": Cave(
            "bss_head", 0x142B5F000, 0x560, ".bss",
            note="mapped zero, no raw data"),
        "idata_padding": Cave(
            "idata_padding", 0x142B6525C, 0x1A4, ".idata",
            _slots(("slash-prefix", "spawn-stub", 0, 0xFD),
                   ("slash-prefix", "gold-stub", 0xFD, 0x64)),
            note="gold stub is placed right after the spawn stub"),
        "tls_padding": Cave(
            "tls_padding", 0x142B66010, 0x1F0, ".tls",
            _slots(("hub-speed", "stub", 0, 0x1A1)),
            note="after the 0x10-byte TLS directory"),
        "rsrc_padding": Cave(
            "rsrc_padding", 0x142B75580, 0x80, ".rsrc",
            _slots(("slash-prefix", "worldedit-stub", 0, 0x7F))),
        "reloc_padding": Cave(
            "reloc_padding", 0x142B8E794, 0x6C, ".reloc",
            _slots(("chat-notice", "stub", 0, 0x6A))),
        "reloc_tail": Cave(
            "reloc_tail", 0x142B8E800, 0x800, ".reloc",
            _slots(("tp-command", "stub", 0x0, 0xFC),
                   ("god-mode", "stub", 0x110, 0x19C),
                   ("slash-prefix", "clear-stub", 0x300, 0x98),
                   ("slash-prefix", "slash-we-replace", 0x398, 0x8F),
                   ("slash-prefix", "hub-trampoline", 0x427, 0x2A),
                   ("slash-prefix", "spawn-helper", 0x460, 0x3A0)),
            note="mapped zero tail after .reloc raw data; the helper ends exactly at +0x800"),
    },
    # ------------------------------------------------------------------ #
    # 2001 - mapped from 1602 by zero-run size, relative position and
    # adjacency.  Every entry is `proposed` until a port agent confirms it.
    # ------------------------------------------------------------------ #
    "2001": {
        "header_slack": Cave(
            "header_slack", 0x140000318, 0xE8, ".headers", status="proposed",
            note="SizeOfHeaders is still 0x400 and 0x318..0x400 is zero"),
        "text_padding": Cave(
            "text_padding", 0x1425E2110, 0xF0, ".text",
            slots=_slots(("hub-online-list-style", "wrapper", 0, 0x62),
                         ("slash-prefix", "decline-mark", 0x62, 0x38),
                         ("slash-prefix", "decline-call", 0xA0, 0x38),
                         ("slash-prefix", "decline-client", 0xD8, 0x8),
                         ("slash-prefix", "decline-flag", 0xE0, 0x1),
                         ("slash-prefix", "decline-len", 0xE8, 0x8)),
            note=".text VA + VirtualSize; zero run, 0 relocs, 0 qword refs"),
        "data_padding": Cave(
            "data_padding", 0x14267B940, 0xC0, ".data",             status="proposed",
            slots=_slots(("hub-online-list-style", "color-globals", 0, 0x8),
                   ("hub-night-vision", "stub", 0x8, 0x47),
                   ("styled-chat-format", "gradient-selector", 0x4F, 0x1)),
            note=".data VA + VirtualSize; same relative slots as 1602 "
                 "(+0 color globals, +8 night-vision stub, +0x4F selector)"),
        "rdata_block": Cave(
            "rdata_block", 0x14270FD29, 0x787, ".rdata",             status="proposed",
            slots=_slots(("styled-chat-format", "stub", 0x37, 0x220),
                   ("summon-1602", "stub", 0x257, 0x1CD),
                   ("styled-chat-format", "stub-extra", 0x427, 0x102),
                   ("chat-notice", "helper", 0x577, 0x65),
                   ("hub-snowman", "rightclick-stub", 0x5DD, 0x3C),
                   ("hub-snowman", "snowman-handler", 0x637, 0xCA),
                   ("hub-snowman", "immune-stub", 0x707, 0x25)),
            note="largest .rdata zero run (1602: 0x757); keep the 1602 relative "
                 "slot offsets so every stub keeps its neighbours"),
        "rdata_markers": Cave(
            "rdata_markers", 0x1426CF2A8, 0x140, ".rdata",             status="proposed",
            slots=_slots(("hub-snowman", "marker-10", 0x0, 0x8),
                   ("hub-potlings", "marker-11", 0x8, 0x8),
                   ("hub-potlings", "marker-12", 0x10, 0x8),
                   ("chat-notice", "marker-table-13", 0x18, 0x8),
                   ("chat-notice", "marker-table-14", 0x20, 0x8),
                   ("chat-notice", "marker-table-15", 0x28, 0x8),
                   ("chat-notice", "marker-table-16", 0x30, 0x8),
                   ("chat-notice", "marker-table-17", 0x38, 0x8),
                   ("chat-notice", "marker-table-18", 0x40, 0x8),
                   ("chat-notice", "marker-table-19", 0x48, 0x8),
                   ("chat-notice", "marker-table-1a", 0x50, 0x8),
                   ("chat-notice", "marker-table-1b", 0x58, 0x8),
                   ("chat-notice", "marker-table-1c", 0x60, 0x8),
                   ("chat-notice", "marker-table-1d", 0x68, 0x8),
                   ("chat-notice", "marker-table-1e", 0x70, 0x8),
                   ("chat-notice", "marker-table-1f", 0x78, 0x8),
                   ("chat-notice", "marker-ret-stub", 0x80, 0x1),
                   ("hub-snowman", "snowman-gate", 0x88, 0x40)),
            note="0x140 zero run, 0 relocs, 0 qword refs; table +0, ret +0x80, gate +0x88"),
                "rdata_gradient": Cave(
            "rdata_gradient", 0x142FBC47F, 0x2B9, ".rdata", status="proposed",
            slots=_slots(("styled-chat-format", "gradient-code", 0, 0x2B9)),
            note="the styled-chat gradient code only; the rest of the 0x501 run "
                 "is the rdata_gradient_tail family"),
        "rdata_tp_player_stub": Cave(
            "rdata_tp_player_stub", 0x142FBC800, 0x180, ".rdata", status="proposed",
            slots=_slots(("tp-command", "player-stub", 0, 0xC6)),
            note="second half of the gradient run; limit 0x180 ends at the run end"),

        "rdata_potlings": Cave(
            "rdata_potlings", 0x1430DB178, 0x3CC, ".rdata",             status="proposed",
            slots=_slots(("hub-potlings", "stub", 0, 0x39A)),
            note="0x3CC run starting 2 bytes after the tp-player run ends, exactly "
                 "the 1602 adjacency"),
                "rdata_back_stub": Cave(
            "rdata_back_stub", 0x1430DAE73, 0x303, ".rdata", status="proposed",
            slots=_slots(("back-command", "stub", 0, 0x2C3)),
            note="ends 2 bytes before the hub-potlings run at 0x1430DB178"),
        "rdata_back_data": Cave(
            "rdata_back_data", 0x142FBC740, 0xC0, ".rdata", status="proposed",
            slots=_slots(("back-command", "data", 0, 0xB6))),
        "rdata_tp_player_data": Cave(
            "rdata_tp_player_data", 0x14313F8D0, 0x130, ".rdata", status="proposed",
            slots=_slots(("tp-command", "player-data", 0, 0x2F))),
        "rdata_summon_table": Cave(
            "rdata_summon_table", 0x142E0AE8C, 0x1F4, ".rdata", status="proposed",
            slots=_slots(("summon-1602", "name-table", 0xB, 0x175)),
            note="0x212 zero run; table at +0xB still fits the 0x175 table"),
        "pdata_padding": Cave(
            "pdata_padding", 0x1431DD710, 0xF0, ".pdata", status="proposed",
            slots=_slots(("slash-prefix", "local-command-scan", 0x0, 0x74),
                         ("slash-prefix", "local-command-miss", 0xD4, 0x6)),
            note="2001 pre-dispatch local-command choke point: the scan runs "
                 "from the first chat hook (slash-prefix main stub) AND from the "
                 "plain T-chat send site; the row table lives in rdata_padding "
                 "so more commands (summon/s) fit; .pdata is marked executable "
                 "by the plan"),
        "rdata_padding": Cave(
            "rdata_padding", 0x142E0AAB0, 0x130, ".rdata", status="proposed",
            slots=_slots(("slash-prefix", "local-command-table", 0, 0x70)),
            note="2001 local-command rows (7 * 16 bytes), claimed by god-mode, "
                 "back-command and summon-1602 through their BUILDS tables"),
        "xdata_padding": Cave(
            "xdata_padding", 0x1433C5B54, 0x4AC, ".xdata", status="proposed",
            slots=_slots(("slash-prefix", "stub", 0, 0x7E),
                         ("slash-prefix", "local-command-router", 0x80, 0x1A),
                         ("slash-prefix", "chat-route", 0x9A, 0x12)),
            note="0xAC file-backed spare + 0x400 mapped page tail up to "
                 "0x1433C6000; the 2001 main stub is 0x7E, the shared "
                 "handler router sits at +0x80 and the T-chat dot routing "
                 "stub at +0x9A (file-backed spare ends at +0xAC)"),
        "bss_head": Cave(
            "bss_head", 0x1433C6A40, 0x5C0, ".bss", status="proposed",
            note="mapped zero tail of the .bss page; the head of .bss is used "
                 "by the client (non-zero at runtime)"),
        "bss_nv_state": Cave(
            "bss_nv_state", 0x1433C65C0, 0x40, ".bss", status="proposed",
            slots=_slots(("hub-night-vision", "state", 0x20, 0x2)),
            note="hub-night-vision's 2-byte state word at .bss+0x5E0; the mod "
                 "extends .bss VirtualSize over it (bss-state-space)"),
        "idata_padding": Cave(
            "idata_padding", 0x1433CC2FC, 0xD04, ".idata", status="proposed",
            slots=_slots(("slash-prefix", "spawn-stub", 0, 0xCB),
                         ("slash-prefix", "gold-stub", 0xCB, 0x5)),
            note="0x104 file-backed spare + 0xC00 mapped page tail up to "
                 "0x1433CD000; gold goes directly after spawn (spawn grew "
                 "0xB7 -> 0xCB with the /hub facing on /spawn, 2026-12-30)"),

        "tls_padding": Cave(
            "tls_padding", 0x1433CD010, 0x1F0, ".tls",
            slots=_slots(("hub-speed", "stub", 0, 0x199),
                         ("slash-prefix", "local-slots", 0x1AA, 0x11),
                         ("slash-prefix", "dispatch-decline", 0x1C0, 0x13))),
        "rsrc_padding": Cave(
            "rsrc_padding", 0x1433DC580, 0x80, ".rsrc",             status="proposed",
            slots=_slots(("slash-prefix", "worldedit-stub", 0, 0x7F)),
            note="same 0x80 spare as 1602; the 0x7F WorldEdit stub still fits"),
        "reloc_padding": Cave(
            "reloc_padding", 0x1433F67E0, 0x20, ".reloc", status="proposed",
            note="only 0x20 - the 1602 chat-notice stub 0x6A no longer fits; "
                 "allocate it in a .rdata run (e.g. 0x14276C7F8, 0x140)"),
        "reloc_tail": Cave(
            "reloc_tail", 0x1433F6800, 0x800, ".reloc", status="proposed",
            slots=_slots(("tp-command", "stub", 0x0, 0xEC),
                   ("god-mode", "stub", 0x110, 0x19C),
                   ("slash-prefix", "clear-stub", 0x2B0, 0x87),
                   ("slash-prefix", "slash-we-replace", 0x338, 0x71),
                   ("slash-prefix", "hub-trampoline", 0x3AA, 0x23),
                   ("slash-prefix", "spawn-helper", 0x3D0, 0x420)),
            note="mapped zero tail .reloc raw end .. page end; the helper ends at "
                 "+0x7F0"),
        "rdata_chat_notice": Cave(
            "rdata_chat_notice", 0x14276C7F8, 0x140, ".rdata", status="proposed",
            slots=_slots(("chat-notice", "stub", 0, 0x6A),
                         ("styled-chat-format", "printer-trampoline", 0x6A, 0x1D)),
            note="the .reloc padding is too small for the chat-notice stub"),
    },
    # ------------------------------------------------------------------ #
    # 2103 - derived from the 2001 map: every family keeps its section,
    # its size (or the whole zero run when that shrank) and its position
    # inside the run.  Slots are intentionally empty: each mod's stub sizes
    # are build-specific and a port agent adds them with its BUILDS table.
    # Every entry is `proposed` until the runtime audit (RUNTIME_VERIFIED).
    # ------------------------------------------------------------------ #
    "2103": {
        "header_slack": Cave(
            "header_slack", 0x140000318, 0xE8, ".headers", status="proposed",
            note="SizeOfHeaders is still 0x400 and 0x318..0x400 is zero"),
        "text_padding": Cave(
            "text_padding", 0x142645970, 0xF0, ".text", status="proposed",
            note=".text VA + VirtualSize; 0x90 file-backed (to raw end) plus "
                 "0x60 of the mapped page tail"),
        "data_padding": Cave(
            "data_padding", 0x1426DE940, 0xC0, ".data", status="proposed",
            note=".data VA + VirtualSize, exactly to raw end (raw - vsize = 0xC0)"),
        "rdata_block": Cave(
            "rdata_block", 0x142EC3A11, 0x787, ".rdata", status="proposed",
            slots=_slots(("hub-snowman", "rightclick-stub", 0x5DD, 0x3C),
                         ("hub-snowman", "snowman-handler", 0x637, 0xCA),
                         ("hub-snowman", "immune-stub", 0x707, 0x25)),
            note="largest .rdata zero run (same 0x787 as 2001); keep the 2001 "
                 "relative slot offsets"),
        "rdata_markers": Cave(
            "rdata_markers", 0x142E3C5D8, 0x140, ".rdata", status="proposed",
            slots=_slots(("hub-snowman", "marker-10", 0x0, 0x8),
                         ("hub-potlings", "marker-11", 0x8, 0x8),
                         ("hub-potlings", "marker-12", 0x10, 0x8),
                         ("hub-snowman", "marker-13", 0x18, 0x8),
                         ("hub-snowman", "marker-14", 0x20, 0x8),
                         ("hub-snowman", "marker-15", 0x28, 0x8),
                         ("hub-potlings", "marker-16", 0x30, 0x8),
                         ("hub-snowman", "snowman-gate", 0x88, 0x40)),
            note="0x140 zero run; table +0, shared ret +0x80, Hall gate +0x88"),
        "rdata_gradient": Cave(
            "rdata_gradient", 0x1430213FF, 0x2B9, ".rdata", status="proposed",
            note="head of the 0x501 run shared with tp-player-stub and back-data"),
        "rdata_tp_player_stub": Cave(
            "rdata_tp_player_stub", 0x143021780, 0x180, ".rdata", status="proposed",
            note="0x501 run +0x381; ends where rdata_back_data starts"),
        "rdata_potlings": Cave(
            "rdata_potlings", 0x143140038, 0x3CC, ".rdata", status="proposed",
            slots=_slots(("hub-potlings", "stub", 0, 0x39A)),
            note="0x3CC run starting 2 bytes after the back-stub run ends"),
        "rdata_back_stub": Cave(
            "rdata_back_stub", 0x14313FD33, 0x303, ".rdata", status="proposed",
            note="0x303 run ending 2 bytes before the potlings run"),
        "rdata_back_data": Cave(
            "rdata_back_data", 0x1430216C0, 0xC0, ".rdata", status="proposed",
            note="0x501 run +0x2C1, right before the tp-player stub"),
        "rdata_tp_player_data": Cave(
            "rdata_tp_player_data", 0x1431A7890, 0x130, ".rdata", status="proposed",
            note="0x18B run +0x1B (2001 run was 0x14B)"),
        "rdata_summon_table": Cave(
            "rdata_summon_table", 0x142EC5788, 0x1F4, ".rdata", status="proposed",
            note="0x212 zero run; the name table starts at +0xB"),
        "pdata_padding": Cave(
            "pdata_padding", 0x143246C40, 0xF0, ".pdata", status="proposed",
            note=".pdata VA + VirtualSize; 0x1C0 file-backed to raw end"),
        "rdata_padding": Cave(
            "rdata_padding", 0x142EC53AC, 0x130, ".rdata", status="proposed",
            slots=_slots(("hub-snowman", "steer-handler", 0, 0x130)),
            note="0x187 zero run (2001 run is 0x187 too)"),
        "xdata_padding": Cave(
            "xdata_padding", 0x143432868, 0x4AC, ".xdata", status="proposed",
            slots=_slots(("hub-snowman", "steer-handler", 0x198, 0x2A5)),
            note=".xdata VA + VirtualSize; 0x198 file-backed + mapped tail; "
                 "hub-snowman's 0x2A5-byte S/W/R handler sits in the free tail "
                 "after slash-prefix's router/chat-route/helper-1 slots"),
        "bss_head": Cave(
            "bss_head", 0x143433A40, 0x5C0, ".bss", status="proposed",
            note="mapped zero tail of the .bss page (last 0x5C0 before page end)"),
        "bss_nv_state": Cave(
            "bss_nv_state", 0x143433A00, 0x40, ".bss", status="proposed",
            note="relocated from .bss+0x5C0: the 2103 client uses the first 4 "
                 "bytes there (d0 07 00 02) at every sampled moment; .bss+0xA00 "
                 "read zero throughout.  The state word keeps the 2001 +0x20 slot"),
        "idata_padding": Cave(
            "idata_padding", 0x143439318, 0xCE8, ".idata", status="proposed",
            slots=_slots(("hub-potlings", "spawn-stub", 0xE8, 0x115)),
            note=".idata VA + VirtualSize; 0xE8 file-backed + tail to page end "
                 "(2001 had 0xD04)"),
        "tls_padding": Cave(
            "tls_padding", 0x14343A010, 0x1F0, ".tls", status="proposed",
            note="after the 0x10-byte TLS directory, to raw end"),
        "rsrc_padding": Cave(
            "rsrc_padding", 0x143449580, 0x80, ".rsrc", status="proposed",
            note=".rsrc VA + VirtualSize, exactly to raw end"),
        "reloc_padding": Cave(
            "reloc_padding", 0x143463990, 0x20, ".reloc", status="proposed",
            note=".reloc VA + VirtualSize; 0x70 file-backed"),
        "reloc_tail": Cave(
            "reloc_tail", 0x143463A00, 0x600, ".reloc", status="proposed",
            note="mapped zero tail .reloc raw end .. page end; 0x200 smaller "
                 "than 2001, so the helper slot must shrink"),
        "rdata_chat_notice": Cave(
            "rdata_chat_notice", 0x142E5F010, 0x140, ".rdata", status="proposed",
            note="0x140 zero run (the .reloc padding stays too small)"),
    },
    # ------------------------------------------------------------------ #
    # 2301 - re-derived from the 2301 exe: every family keeps its section
    # and the position inside its zero run; section-tail families use the
    # 2301 section ends (see docs/builds/2301/caves.md).  Sizes that shrank
    # (.xdata 0x4AC -> 0x148, .reloc tail 0x600 -> 0x400) are the real
    # mapped spare of this build.  Every entry is `proposed` until the
    # runtime audit (RUNTIME_VERIFIED).
    # ------------------------------------------------------------------ #
    "2301": {
        "header_slack": Cave(
            "header_slack", 0x140000318, 0xE8, ".headers", status="proposed",
            note="SizeOfHeaders is still 0x400 and 0x318..0x400 is zero"),
        "text_padding": Cave(
            "text_padding", 0x142626950, 0x6B0, ".text", status="proposed",
            note=".text VA + VirtualSize, 0x6B0 file-backed to the raw end "
                 "(2301: raw end is page-aligned)"),
        "data_padding": Cave(
            "data_padding", 0x1426BF940, 0xC0, ".data", status="proposed",
            note=".data VA + VirtualSize, exactly to raw end (raw - vsize = 0xC0)"),
        "rdata_block": Cave(
            "rdata_block", 0x142ED5319, 0x787, ".rdata", status="proposed",
            note="largest .rdata zero run (0x7B7); keep the 2103 relative slot "
                 "offsets"),
        "rdata_markers": Cave(
            "rdata_markers", 0x142718818, 0x140, ".rdata", status="proposed",
            note="0x140 run bracketed by the same neighbours as 2103 "
                 "(preceded by TSEUGBP at -7, followed by test-guest.json)"),
        "rdata_gradient": Cave(
            "rdata_gradient", 0x14300743F, 0x2B9, ".rdata", status="proposed",
            note="head of the 0x501 run shared with tp-player-stub and back-data"),
        "rdata_tp_player_stub": Cave(
            "rdata_tp_player_stub", 0x1430077C0, 0x180, ".rdata", status="proposed",
            note="0x501 run +0x381; ends where rdata_back_data starts"),
        "rdata_potlings": Cave(
            "rdata_potlings", 0x143127A08, 0x3CC, ".rdata", status="proposed",
            note="0x3CC run starting 2 bytes after the back-stub run ends"),
        "rdata_back_stub": Cave(
            "rdata_back_stub", 0x143127703, 0x303, ".rdata", status="proposed",
            note="0x303 run ending 2 bytes before the potlings run"),
        "rdata_back_data": Cave(
            "rdata_back_data", 0x143007700, 0xC0, ".rdata", status="proposed",
            note="0x501 run +0x2C1, right before the tp-player stub"),
        "rdata_tp_player_data": Cave(
            "rdata_tp_player_data", 0x14318C810, 0x130, ".rdata", status="proposed",
            note="last .rdata run +0x1B (0x20B run, starts at VirtualSize - 0x1B)"),
        "rdata_summon_table": Cave(
            "rdata_summon_table", 0x142E39690, 0x1F4, ".rdata", status="proposed",
            note="0x212 zero run; the name table starts at +0xB"),
        "pdata_padding": Cave(
            "pdata_padding", 0x14322C390, 0xC70, ".pdata", status="proposed",
            note=".pdata zero run (0x70 file-backed to raw end) + mapped tail; "
                 "2301 VirtualSize ends 0x10 into non-zero bytes"),
        "rdata_padding": Cave(
            "rdata_padding", 0x142E392B4, 0x130, ".rdata", status="proposed",
            note="0x187 zero run (2103 run was 0x187 too)"),
        "xdata_padding": Cave(
            "xdata_padding", 0x143419EB8, 0x148, ".xdata", status="proposed",
            note=".xdata VA + VirtualSize, 0x148 file-backed to raw end; no "
                 "mapped tail in 2301 (.bss starts at the next page)"),
        "bss_head": Cave(
            "bss_head", 0x14341AA40, 0x5C0, ".bss", status="proposed",
            note="mapped zero tail of the .bss page (page end - 0x5C0)"),
        "bss_nv_state": Cave(
            "bss_nv_state", 0x14341AA00, 0x40, ".bss", status="proposed",
            note="page end - 0x600; the client used .bss+0x5C0 on 2103/2001, so "
                 "the +0xA00 slot is kept until the 2301 audit"),
        "idata_padding": Cave(
            "idata_padding", 0x1434202FC, 0xCE8, ".idata", status="proposed",
            note=".idata VA + VirtualSize; 0x104 file-backed + tail to page end"),
        "tls_padding": Cave(
            "tls_padding", 0x143421010, 0x1F0, ".tls", status="proposed",
            note="after the 0x10-byte TLS directory, to raw end"),
        "rsrc_padding": Cave(
            "rsrc_padding", 0x143430580, 0x80, ".rsrc", status="proposed",
            note=".rsrc VA + VirtualSize, exactly to raw end"),
        "reloc_padding": Cave(
            "reloc_padding", 0x14344AAEE, 0x112, ".reloc", status="proposed",
            note="last 0x112 zero bytes before .reloc raw end; the 0x20 family "
                 "keeps the 2103 size"),
        "reloc_tail": Cave(
            "reloc_tail", 0x14344AC00, 0x400, ".reloc", status="proposed",
            note="mapped zero tail .reloc raw end .. page end; 0x200 smaller "
                 "than 2103, so slots had to move"),
        "rdata_chat_notice": Cave(
            "rdata_chat_notice", 0x142ED5E78, 0x140, ".rdata", status="proposed",
            note="0x140 run; the 2103 run at 0x142E86FD0 carries a base "
                 "relocation in 2301 and is unusable"),
    },
    # ------------------------------------------------------------------ #
    # 2801 - re-derived from the 2801 exe (SHA-256 bd189af2..., 64,183,808
    # bytes).  Every family keeps its 2301 name, section and position inside
    # its zero run; the evidence and the changed sizes are in
    # docs/builds/2801/caves.md.  Every entry is `proposed` until the runtime
    # audit (RUNTIME_VERIFIED).
    # ------------------------------------------------------------------ #
    "2801": {
        "header_slack": Cave(
            "header_slack", 0x140000318, 0xE8, ".headers", status="proposed",
            note="SizeOfHeaders is still 0x400 and 0x318..0x400 is zero"),
        "text_padding": Cave(
            "text_padding", 0x142DCD4D0, 0xB30, ".text", status="proposed",
            note=".text VA + VirtualSize; whole zero run to page end "
                 "(0x130 file-backed + 0xA00 mapped tail); the 2301 slots "
                 "end at +0x521"),
        "data_padding": Cave(
            "data_padding", 0x142E68770, 0x890, ".data", status="proposed",
            note=".data VA + VirtualSize; whole zero run to .rdata "
                 "(0x90 file-backed + 0x800 mapped tail)"),
        "rdata_block": Cave(
            "rdata_block", 0x143745391, 0x787, ".rdata", status="proposed",
            note="head of the 0xACF zero run; the 32-byte left context is "
                 "unique at 0x143745371 (2301 run 0x142ED5319); keep the 2301 "
                 "relative slot offsets"),
        "rdata_markers": Cave(
            "rdata_markers", 0x1437446F8, 0x140, ".rdata", status="proposed",
            note="0x140 run bracketed by the same neighbours as 2301 "
                 "(TSEUGBP at -7, test-guest.json at +0x140)"),
        "rdata_gradient": Cave(
            "rdata_gradient", 0x143895B3F, 0x2B9, ".rdata", status="proposed",
            note="head of the 0x501 run shared with tp-player-stub and "
                 "back-data; left context unique at 0x143895AFF"),
        "rdata_tp_player_stub": Cave(
            "rdata_tp_player_stub", 0x143895EC0, 0x180, ".rdata", status="proposed",
            note="0x501 run +0x381; ends at the run end (0x143896040)"),
        "rdata_potlings": Cave(
            "rdata_potlings", 0x1439B4878, 0x3CC, ".rdata", status="proposed",
            note="0x3CC run starting 2 bytes after the back-stub run ends; "
                 "left context unique at 0x1439B4838"),
        "rdata_back_stub": Cave(
            "rdata_back_stub", 0x1439B4573, 0x303, ".rdata", status="proposed",
            note="0x303 run ending 2 bytes before the potlings run; left "
                 "context unique at 0x1439B4533"),
        "rdata_back_data": Cave(
            "rdata_back_data", 0x143895E00, 0xC0, ".rdata", status="proposed",
            note="0x501 run +0x2C1, right before the tp-player stub"),
        "rdata_tp_player_data": Cave(
            "rdata_tp_player_data", 0x143A18FD0, 0x30, ".rdata", status="proposed",
            note=".rdata VA + VirtualSize; same relative slack as 2301 (zero "
                 "run starts 0x1B before VirtualSize end), but 2801 has no "
                 ".rdata mapped tail: run 0x143A18FB5..0x143A19000, 0x30 from "
                 "VirtualSize end; the 0x29-byte 2301 slot still fits at +0"),
        "rdata_summon_table": Cave(
            "rdata_summon_table", 0x14372E238, 0x1F4, ".rdata", status="proposed",
            note="start of the 0x212 run; left context unique at 0x14372E1F8; "
                 "the name table starts at +0xB"),
        "pdata_padding": Cave(
            "pdata_padding", 0x143ACD960, 0x6A0, ".pdata", status="proposed",
            note=".pdata VA + VirtualSize; whole zero run to page end "
                 "(0xA0 file-backed + 0x600 tail); 2301 had 0xC70, the 2301 "
                 "slots end at +0x116"),
        "rdata_padding": Cave(
            "rdata_padding", 0x14372DE5C, 0x130, ".rdata", status="proposed",
            note="start of the 0x187 run; left context unique at 0x14372DE1C"),
        "xdata_padding": Cave(
            "xdata_padding", 0x143D05DE4, 0x21C, ".xdata", status="proposed",
            note=".xdata VA + VirtualSize; whole zero run to page end "
                 "(0x1C file-backed + 0x200 mapped tail); the 2301 slots end "
                 "at +0x148"),
        "bss_head": Cave(
            "bss_head", 0x143D06A40, 0x5C0, ".bss", status="proposed",
            note="mapped zero tail of the .bss page (page end - 0x5C0); "
                 ".bss VirtualSize is 0x640"),
        "bss_nv_state": Cave(
            "bss_nv_state", 0x143D06A00, 0x40, ".bss", status="proposed",
            note="page end - 0x600 (.bss + 0xA00), same scheme as 2301; "
                 ".bss VirtualSize is 0x640"),
        "idata_padding": Cave(
            "idata_padding", 0x143D0C2FC, 0xD04, ".idata", status="proposed",
            note=".idata VA + VirtualSize; whole zero run to page end "
                 "(0x104 file-backed + 0xC00 mapped tail)"),
        "tls_padding": Cave(
            "tls_padding", 0x143D0D010, 0x1F0, ".tls", status="proposed",
            note="after the 0x10-byte TLS directory, to raw end"),
        "rsrc_padding": Cave(
            "rsrc_padding", 0x143D1C580, 0x80, ".rsrc", status="proposed",
            note=".rsrc VA + VirtualSize, to raw end; zero run continues to "
                 "page end (0xA80)"),
        "reloc_padding": Cave(
            "reloc_padding", 0x143D3B61C, 0x1E4, ".reloc", status="proposed",
            note=".reloc VA + VirtualSize .. raw end; whole zero run before "
                 "raw end (2301 had 0x112)"),
        "reloc_tail": Cave(
            "reloc_tail", 0x143D3B800, 0x800, ".reloc", status="proposed",
            note="mapped zero tail .reloc raw end .. page end (2301 had "
                 "0x400); the 2301 slots end at +0x3DA"),
        "rdata_chat_notice": Cave(
            "rdata_chat_notice", 0x1437488D8, 0x140, ".rdata", status="proposed",
            note="0x140 run; right context network_timeout... unique at "
                 "0x143748A18, left neighbour ends with RAEHBP at -6"),
    },
}


# --------------------------------------------------------------------------- #
# Runtime verification
#
# A static zero run in the file is not proof: the loader applies base
# relocations and fills the IAT before the first thread runs, and the client
# writes its own .data/.bss afterwards.  A cave is "runtime-verified" only when
# its whole range was read with ReadProcessMemory from a live client and stayed
# zero at every sampled moment (first frame, after sign-in, Home, Hub).
#
# 2026-12-21, build 2001, one vanilla client (no mods) on 127.0.0.1:28444:
# every family below read as zero at all four moments, page protection RW/R
# (see docs/tooling/UPDATING.md).  The audit found four families that were NOT
# free (their runs start inside relocated pointers) and one .bss family the
# client uses; they were relocated to the VAs in CAVES above.
#
# 2026-12-21, build 2103, one vanilla client (0 patches), ASLR-relocated image
# (base 0x7ff6a9270000, caves read as base + RVA): sampled every ~0.7 s from
# process creation through sign-in, the first realm, .hub and .home.  Every
# family read zero at every sample; bss_nv_state was used by the client at
# .bss+0x5C0 (d0 07 00 02) and was relocated to .bss+0xA00 (re-audited free).
#
# 2026-12-23, build 2301, one vanilla client (0 patches, throwaway account and
# saves root), ASLR-relocated image (caves read as PEB base + RVA), sampled
# every 0.5 s from the first frame through password-form sign-in, Home and
# .hub.  23 of the 24 families read zero at every sample with RW/R/RX
# protection.  rdata_god_stub (0x142E68755) was NOT free: a DIR64 base
# relocation at 0x142E68750 covers its first bytes (the file is zero there,
# the loaded image is not).  god-mode's stub moved to text_padding+0x380
# (0x142626CD0, a mapped zero tail of the audited text_padding family) and is
# a memory-mode patch; its new site awaits the one-family audit.
# --------------------------------------------------------------------------- #
RUNTIME_VERIFIED = {
    "2001": frozenset({
        "header_slack", "text_padding", "data_padding", "rdata_block",
        "rdata_markers", "rdata_gradient",
        "rdata_tp_player_stub", "rdata_potlings", "rdata_back_stub",
        "rdata_back_data", "rdata_tp_player_data", "rdata_summon_table",
        "pdata_padding", "rdata_padding", "xdata_padding", "bss_head",
        "bss_nv_state", "idata_padding", "tls_padding", "rsrc_padding",
        "reloc_padding", "reloc_tail", "rdata_chat_notice",
    }),
    "2103": frozenset({
        "header_slack", "text_padding", "data_padding", "rdata_block",
        "rdata_markers", "rdata_gradient",
        "rdata_tp_player_stub", "rdata_potlings", "rdata_back_stub",
        "rdata_back_data", "rdata_tp_player_data", "rdata_summon_table",
        "pdata_padding", "rdata_padding", "xdata_padding", "bss_head",
        "bss_nv_state", "idata_padding", "tls_padding", "rsrc_padding",
        "reloc_padding", "reloc_tail", "rdata_chat_notice",
    }),
    "2301": frozenset({
        "header_slack", "text_padding", "data_padding", "rdata_block",
        "rdata_markers", "rdata_gradient",
        "rdata_tp_player_stub", "rdata_potlings", "rdata_back_stub",
        "rdata_back_data", "rdata_tp_player_data", "rdata_summon_table",
        "pdata_padding", "rdata_padding", "xdata_padding", "bss_head",
        "bss_nv_state", "idata_padding", "tls_padding", "rsrc_padding",
        "reloc_padding", "reloc_tail", "rdata_chat_notice",
    }),
    # 2026-12-31, build 2801: one vanilla client (0 patches, throwaway account
    # `audit2801a`, fresh saves root, dev server 127.0.0.1:28444), ASLR image,
    # sampled every 0.5 s by _re/cave_audit.py.  Pass 1 (210 s): process start
    # through password-form sign-in and the first Home.  Pass 2 (170 s): the
    # same, then `.hub` (the Hall roster with the sparring dummy was served)
    # and `.home` again.  All 23 families read zero at every sample with
    # RW / R / RX protection; no family had to move
    # (docs/builds/2801/cave-audit.md, cave-audit-pass1.md).
    "2801": frozenset({
        "header_slack", "text_padding", "data_padding", "rdata_block",
        "rdata_markers", "rdata_gradient",
        "rdata_tp_player_stub", "rdata_potlings", "rdata_back_stub",
        "rdata_back_data", "rdata_tp_player_data", "rdata_summon_table",
        "pdata_padding", "rdata_padding", "xdata_padding", "bss_head",
        "bss_nv_state", "idata_padding", "tls_padding", "rsrc_padding",
        "reloc_padding", "reloc_tail", "rdata_chat_notice",
    }),
}


def runtime_verified(build_id, name):
    """True when the cave was confirmed zero in a live client (see above)."""
    return name in RUNTIME_VERIFIED.get(builds.by_id(build_id).id, frozenset())


def audit_status(build_id):
    """``(runtime-verified names, still-proposed names)`` for one build's map."""
    entries = for_build(build_id)
    verified = [name for name in entries if runtime_verified(build_id, name)]
    proposed = [name for name in entries if name not in verified]
    return verified, proposed


def for_build(build_id):
    """The cave map of one build id.

    A registered build whose port has not mapped its caves yet has no entry
    here: it returns an empty map (and ``audit_status`` reports 0/0) instead of
    failing, so the launcher's dry run still works for a freshly registered
    build.
    """
    return CAVES.get(builds.by_id(build_id).id, {})


def cave(build_id, name):
    """One named cave of one build."""
    return for_build(build_id)[name]


def hosts(build_id, mod):
    """``[(cave, slot)]`` for every slot of ``mod`` in this build's map."""
    found = []
    for entry in for_build(build_id).values():
        for slot in entry.slots:
            if slot.mod == mod:
                found.append((entry, slot))
    return found
