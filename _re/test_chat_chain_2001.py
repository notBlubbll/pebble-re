"""Composed 2001 chat-submit and stat chains: every hook together on build 2001.

Each port test checks one mod's stub in isolation.  These tests instead run the
*composed* plan: the pristine 2001 exe with every 2001 byte patch of the default
roster applied, executed from the real chat-submit entry (``0x140079310``) or at
the per-tick stat block (``0x14033B86D``), with the client's own calls stubbed
out.  They catch the integration bugs a per-mod test cannot: a hook that
clobbers a register a later hook in the same chain depends on, or a stub that
resumes at an address whose ABI contract it does not satisfy.

The 2001 chain (``.opencode-findings/2001/commands-anchors.md``)::

    trim -> slash main -> tp -> WorldEdit router -> hub-speed -> dispatcher

Requires the 2001 executable and the znw_pb-server mods (submodule or
``PEBBLE_EXTRA_MODS``); skipped otherwise.  Nothing launches the game.
"""
import os
import struct
from pathlib import Path
import sys
import unittest

try:
    import pefile
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_RDI, UC_X86_REG_RIP, UC_X86_REG_R8,
                                   UC_X86_REG_RSI, UC_X86_REG_RSP, UC_X86_REG_R13,
                                   UC_X86_REG_R14, UC_X86_REG_R15,
                                   UC_X86_REG_RAX, UC_X86_REG_XMM0, UC_X86_REG_XMM1)
except ImportError:                                        # pragma: no cover
    Uc = None

from mods.clientside.src import builds, pbmod

CLIENT, TEXT, STACK = 0x30000000, 0x50000000, 0x40001000

SUBMODULE_MODS = Path(__file__).resolve().parents[1] / "mods" / "znw" / "mods"
EXTRA_MODS = Path(os.environ["PEBBLE_EXTRA_MODS"]) if os.environ.get("PEBBLE_EXTRA_MODS") else SUBMODULE_MODS
EXE = builds.by_id("2001").find_exe()
HAVE = (Uc is not None and EXE is not None and EXTRA_MODS.is_dir()
        and any(EXTRA_MODS.glob("*/*_1602.py")))


class _Chain:
    """The composed 2001 plan in unicorn, with the client's calls stubbed."""

    source = None
    plans = {}

    @classmethod
    def plan(cls, routing):
        if routing not in cls.plans:
            from mods.clientside.src import build_pbmod
            if cls.source is None:
                cls.source = Path(EXE).read_bytes()
            mods = build_pbmod.default_mods(
                cls.source, worldedit_routing=routing, build=None,
                environ={"PEBBLE_EXTRA_MODS": str(EXTRA_MODS)})
            patched, _ = pbmod.apply_mods(cls.source, mods)
            cls.plans[routing] = (mods, patched)
        return cls.plans[routing]

    def __init__(self, routing="server", image_base=None):
        mods, patched = self.plan(routing)
        pe = pefile.PE(data=self.source, fast_load=True)
        self.preferred = pe.OPTIONAL_HEADER.ImageBase
        self.base = self.preferred if image_base is None else image_base
        self.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF
        self.uc.mem_map(self.base, size)
        for section in pe.sections:
            raw = patched[section.PointerToRawData:section.PointerToRawData
                          + section.SizeOfRawData]
            self.uc.mem_write(self.base + section.VirtualAddress,
                              raw + bytes(section.SizeOfRawData - len(raw)))
        for mod in mods:
            for patch in mod["patches"]:
                if "va" in patch:
                    self.uc.mem_write(self.at(patch["va"]), patch["patch"])
        self.uc.mem_map(CLIENT, 0x20000)
        self.uc.mem_map(TEXT, 0x4000)
        self.uc.mem_map(STACK - 0x4000, 0x8000)

    def at(self, va):
        """The runtime address of a preferred-base image VA."""
        return self.base + (va - self.preferred)

    def fake_ret(self):
        rsp = self.uc.reg_read(UC_X86_REG_RSP)
        target = struct.unpack("<Q", bytes(self.uc.mem_read(rsp, 8)))[0]
        self.uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        self.uc.reg_write(UC_X86_REG_RIP, target)


@unittest.skipUnless(HAVE, "2001 executable or znw_pb-server mods not available")
class ChatChain2001Tests(unittest.TestCase):
    """One chat line through every 2001 hook of the plan, together."""

    @classmethod
    def setUpClass(cls):
        from mods.clientside.src import (back_command_1207, god_mode_1207,
                                        slash_prefix_1207 as slash)
        _Chain.plan("server")          # loads the extra mods into sys.modules
        hub_speed_1602 = sys.modules["hub_speed_1602"]
        cls.slash = slash
        cls.H = slash._H2001
        cls.DATA = slash._H2001_DATA
        cls.GOD = builds.mod_table(god_mode_1207, "2001")
        cls.BACK = builds.mod_table(back_command_1207, "2001")
        cls.HS = hub_speed_1602._table(_Chain.source or Path(EXE).read_bytes())[1]

    def run_chat(self, text, routing="server", dispatcher_handles=False,
                 realm=0, flag=0, fields=None, route=False, image_base=None,
                 forward=False):
        chain = _Chain(routing, image_base=image_base)
        uc, H, DATA = chain.uc, self.H, self.DATA
        A = chain.at
        events, dispatches, prints, teleports, damages = [], [], [], [], []
        send_texts = []
        uc.mem_write(TEXT, text + b"\0" * 4)
        for offset, payload in (fields or {}).items():
            uc.mem_write(CLIENT + offset, payload)
        uc.mem_write(CLIENT + H["REALM"], struct.pack("<i", realm))
        uc.mem_write(CLIENT + H["POSITION"], struct.pack("<fff", 1.0, 2.0, 3.0))
        uc.mem_write(CLIENT + H["PREVIOUS"], struct.pack("<fff", 4.0, 5.0, 6.0))
        uc.mem_write(CLIENT + H["VELOCITY"], struct.pack("<fff", 7.0, 8.0, 9.0))
        uc.mem_write(CLIENT + H["YAW"], struct.pack("<f", 0.25))
        uc.mem_write(CLIENT + H["PITCH"], struct.pack("<f", 0.5))
        uc.mem_write(CLIENT + H["COINS"], struct.pack("<I", 7))
        uc.mem_write(CLIENT + H["FLY_CAP"], b"\x01")
        uc.mem_write(CLIENT + H["FLY_TOGGLE"], b"\x00")
        uc.mem_write(CLIENT + 0xB354, b"\x01")
        uc.mem_write(CLIENT + H["SPAWN"], struct.pack("<fff", 12.5, 65.0, 34.5))
        uc.mem_write(CLIENT + H["RESPAWN"], struct.pack("<fff", 12.5, 65.0, 34.5))
        uc.mem_write(A(H["HELPER_ADDRESS"]) + DATA["hub_flag"], bytes([flag]))
        uc.mem_write(STACK + 0x70, struct.pack("<Q", CLIENT))
        terminals = {A(H["EPILOGUE"]): "epilogue", A(H["CHAT_PATH"]): "chat"}
        if route:
            # Enter at the T-chat routing block (0x14004D9A3): the plain-chat
            # path is then a terminal too, before it builds/sends a message.
            terminals[A(0x14004DE90)] = "plain_chat"
        if forward:
            # A declined dot line must cross into the stock chat send: keep
            # running through the local display path and the chain epilogue.
            # A line a local handler consumed returns to the cleanup instead.
            terminals = {A(0x14004DE90): "send", A(0x14004FF78): "cleanup"}
        forward_calls = ({A(0x1425BF3F0), A(0x1403243D0), A(0x141AA4430)}
                         if forward else set())
        # summon-1602 spawns through the client's own collections and sends
        # its SYNC ping; stub those calls like the other client functions.
        summon_calls = {A(0x140ABBF00): "mob_spawn",
                        A(0x140A889A0): "critter_spawn",
                        A(0x140FC7220): "summon_send"}

        def on_code(uc, address, size, userdata):
            if address in summon_calls:
                events.append(summon_calls[address])
                chain.fake_ret()
            elif address in forward_calls:
                events.append("forward_call")
                chain.fake_ret()
            elif address in terminals:
                if address == A(0x14004DE90):
                    send_texts.append(bytes(uc.mem_read(
                        uc.reg_read(UC_X86_REG_R14), uc.reg_read(UC_X86_REG_R15))))
                events.append(terminals[address])
                uc.emu_stop()
            elif address == A(H["TRIM"]):
                events.append("trim")
                uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RCX))
                chain.fake_ret()
            elif address == A(H["PRINTER"]):
                prints.append(bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RDX),
                                                uc.reg_read(UC_X86_REG_R8))))
                events.append("printer")
                chain.fake_ret()
            elif address == A(H["MODE_APPLY"]):
                events.append("mode_apply")
                chain.fake_ret()
            elif self.GOD is not None and address == A(self.GOD.MAX_HEALTH):
                events.append("max_health")
                uc.reg_write(UC_X86_REG_RAX, 20)
                chain.fake_ret()
            elif address == A(H["DISPATCHER"]):
                rdx, r8 = uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8)
                dispatches.append(dict(rcx=uc.reg_read(UC_X86_REG_RCX),
                                       rbx=uc.reg_read(UC_X86_REG_RBX),
                                       rsi=uc.reg_read(UC_X86_REG_RSI),
                                       rdi=uc.reg_read(UC_X86_REG_RDI),
                                       rdx=rdx, r8=r8,
                                       text=bytes(uc.mem_read(rdx, r8))))
                events.append("dispatcher")
                uc.reg_write(UC_X86_REG_RAX, 1 if dispatcher_handles else 0)
                chain.fake_ret()
            elif address == A(H["TELEPORT"]):
                teleports.append(address)
                events.append("teleport")
                chain.fake_ret()
            elif self.BACK is not None and address == A(self.BACK.DAMAGE_RESUME):
                # The kill stub enters the death function past its prologue
                # with the three entry pushes on the stack: emulate its
                # epilogue (pop r15/r14/r13, then ret to kill_return).
                rsp = uc.reg_read(UC_X86_REG_RSP)
                target = struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x18, 8)))[0]
                damages.append(target)
                events.append("damage")
                uc.reg_write(UC_X86_REG_RSP, rsp + 0x20)
                uc.reg_write(UC_X86_REG_RIP, target)
            elif address == A(0x1400357A0):
                events.append("slash_parser")
                uc.reg_write(UC_X86_REG_RAX, 0)
                chain.fake_ret()
            elif address == A(H["STUB_ADDRESS"]):
                events.append("slash_main_stub")
            elif address == A(H["REPLACE_STUB_ADDRESS"]):
                events.append("router_stub")
            elif address == A(self.HS.STUB_ADDRESS):
                events.append("hub_speed_stub")
            elif address == A(0x1430DAE73):
                events.append("tp_player_stub")
            elif address == A(0x1433F6800):
                events.append("tp_coord_stub")
            elif address == A(H["WE_STUB_ADDRESS"]):
                events.append("we_stub")
            elif address == A(H["TRAMPOLINE_ADDRESS"]):
                events.append("trampoline")
            elif address == A(H["HELPER_ADDRESS"]) + self.slash._H2001_CODE:
                events.append("helper")

        uc.hook_add(UC_HOOK_CODE, on_code)
        if forward:
            # Enter at the routing block (route) or at the stock command block
            # (0x14004D9B6) so the real call site and its cave run; rdi = client,
            # r14 = text, r15 = length.
            uc.reg_write(UC_X86_REG_RDI, CLIENT)
            uc.reg_write(UC_X86_REG_R14, TEXT)
            uc.reg_write(UC_X86_REG_R15, len(text))
            uc.reg_write(UC_X86_REG_RSP, STACK)
            uc.emu_start(A(0x14004D9A3 if route else 0x14004D9B6), 0, count=200000)
        elif route:
            # Registers as the real routing block sees them: rdi = client,
            # r14 = text, r15 = length.  The chain entry sets rbx from rcx.
            uc.reg_write(UC_X86_REG_RDI, CLIENT)
            uc.reg_write(UC_X86_REG_R14, TEXT)
            uc.reg_write(UC_X86_REG_R15, len(text))
            uc.reg_write(UC_X86_REG_RSP, STACK)
            uc.emu_start(A(0x14004D9A3), 0, count=60000)
        else:
            uc.reg_write(UC_X86_REG_RBX, CLIENT)
            uc.reg_write(UC_X86_REG_RCX, CLIENT)
            uc.reg_write(UC_X86_REG_RDX, TEXT)
            uc.reg_write(UC_X86_REG_R8, len(text))
            uc.reg_write(UC_X86_REG_RSP, STACK)
            uc.emu_start(A(0x140079310), 0, count=200000)
        return dict(events=events, dispatches=dispatches, prints=prints,
                    teleports=teleports, damages=damages, send_texts=send_texts,
                    text=bytes(uc.mem_read(TEXT, len(text) + 4)),
                    god_flag=(bytes(uc.mem_read(
                        A(self.GOD.STUB_ADDRESS) + self.GOD.FLAG_OFFSET, 1))[0]
                        if self.GOD is not None else None),
                    position=struct.unpack("<fff", bytes(uc.mem_read(
                        CLIENT + H["POSITION"], 12))),
                    pending=struct.unpack("<H", bytes(uc.mem_read(
                        A(H["HELPER_ADDRESS"]) + DATA["pending"], 2)))[0],
                    hub_flag=bytes(uc.mem_read(
                        A(H["HELPER_ADDRESS"]) + DATA["hub_flag"], 1))[0],
                    coins=struct.unpack("<I", bytes(uc.mem_read(
                        CLIENT + H["COINS"], 4)))[0],
                    decline_flag=bytes(uc.mem_read(
                        A(self.slash.DECLINE_FLAG_ADDRESS), 1))[0],
                    final_rip=uc.reg_read(UC_X86_REG_RIP))

    def assert_chain_dispatch(self, got, expected_text):
        """Exactly one dispatcher call, with the 2001 chain ABI intact."""
        self.assertEqual(len(got["dispatches"]), 1, got["dispatches"])
        call = got["dispatches"][0]
        self.assertEqual(call["rcx"], CLIENT)
        self.assertEqual(call["rbx"], CLIENT)
        self.assertEqual(call["rdx"], call["rsi"], "rdx is not the text pointer")
        self.assertEqual(call["r8"], call["rdi"], "r8 is not the text length")
        self.assertEqual(call["text"], expected_text[:len(call["text"])])


    def test_hub_and_hall_arm_the_snap_and_still_dispatch(self):
        for text, expected, flag in ((b"/hub", b".hub", 0), (b".hub", b".hub", 0),
                                     (b"/hall", b".hall", 2)):
            with self.subTest(text=text):
                got = self.run_chat(text)
                self.assert_chain_dispatch(got, expected)
                self.assertEqual(got["pending"], self.slash._ARM_TICKS)
                self.assertEqual(got["hub_flag"], flag)

    def test_hub_inside_our_hub_is_swallowed(self):
        for text in (b"/hub", b".hub"):
            with self.subTest(text=text):
                got = self.run_chat(text, realm=1, flag=1)
                self.assertEqual(got["dispatches"], [])
                self.assertEqual(len(got["prints"]), 1)
                self.assertEqual(got["pending"], 0)

    def test_tp_is_handled_before_the_dispatcher(self):
        got = self.run_chat(b"/tp 1 2 3")
        self.assertEqual(got["dispatches"], [])
        self.assertEqual(len(got["teleports"]), 1)
        self.assertIn("epilogue", got["events"])
        got = self.run_chat(b"/tp Notch")
        # The player form is server-side on 2001: the client forwards it.
        self.assert_chain_dispatch(got, b".tp Notch")
        self.assertEqual(got["teleports"], [])
        self.assertEqual(got["prints"], [])

    def test_worldedit_routing(self):
        # server routing leaves // lines for the server: the dispatcher sees them
        for text in (b"//set", b"//pos1"):
            with self.subTest(text=text, routing="server"):
                got = self.run_chat(text, routing="server")
                self.assert_chain_dispatch(got, text)
        # local routing shifts //x to /x and reads it in the WE stub first
        for text, expected in ((b"//set", b".set"), (b"//pos1", b".pos1")):
            with self.subTest(text=text, routing="local"):
                got = self.run_chat(text, routing="local")
                self.assertIn("we_stub", got["events"])
                self.assert_chain_dispatch(got, expected)

    def test_relocated_image_base_keeps_the_chain(self):
        # The loader relocates code, not patch data: a handler stored as an
        # absolute preferred-base pointer jumps into unmapped memory here.
        base = 0x7FF700000000
        for text in (b".hub", b".home", b"hello"):
            with self.subTest(text=text):
                got = self.run_chat(text, dispatcher_handles=True, image_base=base)
                self.assert_chain_dispatch(got, text)
        got = self.run_chat(b".godmode", dispatcher_handles=True, image_base=base)
        self.assertEqual(got["dispatches"], [])
        self.assertEqual(got["god_flag"], 1)
        fields = {self.BACK.DEATH_REALM_LEN: struct.pack("<Q", 0),
                  self.BACK.REALM_TAG: struct.pack("<Q", 0xFFFFFFFFFFFFFFFF),
                  self.BACK.DEATH_POS: struct.pack("<fff", 10.0, 20.0, 30.0)}
        got = self.run_chat(b".back", dispatcher_handles=True, fields=fields,
                            image_base=base)
        self.assertEqual(got["dispatches"], [])
        self.assertEqual(got["prints"], [b"\xc2\xa7aBack to where you died."])

    def test_speed_is_consumed_by_its_hook(self):
        got = self.run_chat(b".speed 3")
        self.assertEqual(got["dispatches"], [])
        self.assertEqual(got["prints"], [b"\xc2\xa7aSpeed set."])

    def test_dot_commands_and_plain_chat_reach_the_dispatcher(self):
        for text in (b".home", b"hello", b".zzz"):
            with self.subTest(text=text):
                got = self.run_chat(text, dispatcher_handles=text != b"hello")
                self.assert_chain_dispatch(got, text)

    def test_four_byte_dot_command_keeps_the_text_abi(self):
        # The trampoline compares ``.hub`` by loading eax; before the fix its
        # resume path left rax = the compared dword, so the tp hook read from
        # 0x7a7a7a2e.  ``.zzz`` is the shortest dot command that is not .hub.
        got = self.run_chat(b".zzz")
        self.assert_chain_dispatch(got, b".zzz")

    def test_helper_fall_through_keeps_the_text_abi(self):
        # The clear-stub fall-through rewrites the leading '/' to '.' after
        # loading eax for its comparisons; it must restore rax/rdx before
        # resuming at 0x140079392.
        got = self.run_chat(b"/where")
        self.assert_chain_dispatch(got, b".where")

    def test_clearchat_and_aliases(self):
        got = self.run_chat(b"/clearchat")
        self.assertIn("slash_parser", got["events"])
        got = self.run_chat(b"/cc")
        self.assertEqual([d["text"] for d in got["dispatches"]], [b"/clearchat"])

    def test_local_helper_commands(self):
        got = self.run_chat(b"/spawn")
        self.assertIn("epilogue", got["events"])
        got = self.run_chat(b"/fly")
        self.assertEqual(len(got["prints"]), 1)
        got = self.run_chat(b"/gold 5")
        self.assertEqual(got["coins"], 5)
        # summon-1602 owns the row and spawns critters on 2001 now: the line is
        # consumed locally (critter spawn + SYNC ping), never dispatched.
        got = self.run_chat(b"/summon pig")
        self.assertEqual(got["dispatches"], [])
        self.assertIn("critter_spawn", got["events"])
        self.assertIn("summon_send", got["events"])
        self.assertIn("epilogue", got["events"])

    def test_local_table_consumes_godmode_and_god(self):
        # The dispatcher treats dot commands as server commands and reports
        # "handled" (al != 0); with dispatcher_handles=True the old chain let
        # it swallow .godmode before the plain-chat god hook could run.
        for text in (b".godmode", b".god", b"/godmode", b"/god"):
            with self.subTest(text=text):
                got = self.run_chat(text, dispatcher_handles=True)
                self.assertEqual(got["dispatches"], [])
                self.assertEqual(got["prints"], [b"\xc2\xa7aGod mode enabled."])
                self.assertEqual(got["god_flag"], 1)
                self.assertIn("epilogue", got["events"])

    def test_local_table_consumes_heal(self):
        for text in (b".heal", b"/heal"):
            with self.subTest(text=text):
                got = self.run_chat(text, dispatcher_handles=True)
                self.assertEqual(got["dispatches"], [])
                self.assertEqual(got["prints"], [b"\xc2\xa7aHealed."])
                self.assertIn("max_health", got["events"])
                self.assertIn("epilogue", got["events"])

    def test_local_table_consumes_back(self):
        fields = {self.BACK.DEATH_REALM_LEN: struct.pack("<Q", 0),
                  self.BACK.REALM_TAG: struct.pack("<Q", 0xFFFFFFFFFFFFFFFF),
                  self.BACK.DEATH_POS: struct.pack("<fff", 10.0, 20.0, 30.0)}
        for text in (b".back", b"/back"):
            with self.subTest(text=text):
                got = self.run_chat(text, dispatcher_handles=True, fields=fields)
                self.assertEqual(got["dispatches"], [])
                self.assertEqual(got["prints"], [b"\xc2\xa7aBack to where you died."])
                self.assertAlmostEqual(got["position"][0], 10.0, places=4)
                self.assertAlmostEqual(got["position"][1], 20.5, places=4)
                self.assertAlmostEqual(got["position"][2], 30.0, places=4)

    def test_local_table_consumes_kill(self):
        fields = {self.BACK.DEAD: b"\x00",
                  self.BACK.FLY_CAPABILITY: b"\x01",
                  self.BACK.FLY_TOGGLE: b"\x01",
                  self.BACK.HURT_COOLDOWN: struct.pack("<i", 5),
                  self.BACK.HEALTH: struct.pack("<i", 10)}
        for text in (b".kill", b"/kill"):
            with self.subTest(text=text):
                got = self.run_chat(text, dispatcher_handles=True, fields=fields)
                self.assertEqual(got["dispatches"], [])
                self.assertEqual(len(got["damages"]), 1)
                self.assertIn("damage", got["events"])
                self.assertIn("epilogue", got["events"])

    def test_tp_player_reaches_the_dispatcher(self):
        # .tp <player> is not consumed on 2001: the server owns the player form.
        got = self.run_chat(b".tp Notch", dispatcher_handles=True)
        self.assert_chain_dispatch(got, b".tp Notch")
        self.assertEqual(got["teleports"], [])
        self.assertEqual(got["prints"], [])

    def test_local_table_respects_the_command_boundary(self):
        # A prefix only claims a whole command word: these are server
        # commands (or plain text) and must still reach the dispatcher once.
        for text in (b".godx", b".godmodes", b".healx", b".backup", b".killer",
                     b"hello"):
            with self.subTest(text=text):
                got = self.run_chat(text, dispatcher_handles=True)
                self.assert_chain_dispatch(got, text)

    def test_route_dot_lines_into_the_chain(self):
        # The T-chat routing block tested only '/' before the routing patch;
        # every line starting with '.' now enters the chain like '/' does.
        for text in (b".godmode", b".god", b".heal", b".back", b".kill",
                     b".speed 3", b".tp 100 65 100", b".hub", b".home",
                     b".zzz", b"..", b". ", b".godmode extra"):
            with self.subTest(text=text):
                got = self.run_chat(text, route=True)
                self.assertNotIn("plain_chat", got["events"], got["events"])

    def test_route_keeps_slash_and_plain_chat(self):
        for text in (b"/godmode", b"/hub", b"//pos1"):
            with self.subTest(text=text):
                got = self.run_chat(text, route=True)
                self.assertNotIn("plain_chat", got["events"], got["events"])
        for text in (b"hello", b"", b"!", b" /spaced", b",comma", b"1st"):
            with self.subTest(text=text):
                got = self.run_chat(text, route=True)
                self.assertIn("plain_chat", got["events"])

    def test_route_dot_godmode_is_consumed_end_to_end(self):
        # From the real routing block, through the chain, to the local
        # handler: no dispatcher call, the god flag is set.
        got = self.run_chat(b".godmode", route=True, dispatcher_handles=True)
        self.assertEqual(got["dispatches"], [])
        self.assertEqual(got["prints"], [b"\xc2\xa7aGod mode enabled."])
        self.assertEqual(got["god_flag"], 1)
        self.assertIn("epilogue", got["events"])

    def test_route_is_position_independent(self):
        # The live client is ASLR'd (observed base 0x7FF77A570000): the routing
        # hook and stub are rel32-only, so the same decision holds at a slid
        # base, all the way through the chain.
        base = 0x7FF700000000
        for text in (b".godmode", b"/godmode", b"//pos1", b". "):
            with self.subTest(text=text):
                got = self.run_chat(text, route=True, image_base=base,
                                    dispatcher_handles=True)
                self.assertNotIn("plain_chat", got["events"], got["events"])
        for text in (b"hello", b"", b"!"):
            with self.subTest(text=text):
                got = self.run_chat(text, route=True, image_base=base)
                self.assertIn("plain_chat", got["events"])
        got = self.run_chat(b".godmode", route=True, image_base=base,
                            dispatcher_handles=True)
        self.assertEqual(got["dispatches"], [])
        self.assertEqual(got["god_flag"], 1)

    def test_declined_dot_lines_cross_the_send_boundary_once(self):
        # A dot line the dispatcher declines (every server-owned dot command)
        # must leave through the stock plain-chat send exactly once, with the
        # text the chain settled on - from the routed T-chat entry (route) and
        # from the chain entry (a '/' line rewritten to '.').
        cases = ((b".hub", "server", b".hub", False),
                 (b".where", "server", b".where", False),
                 (b".test", "server", b".test", False),
                 (b".tpa someone", "server", b".tpa someone", False),
                 (b".tp Nobody", "server", b".tp Nobody", False),
                 (b"/hub", "server", b".hub", False),
                 (b"/where", "server", b".where", False),
                 (b"//pos1", "local", b".pos1", False),
                 (b".hub", "server", b".hub", True))
        for text, routing, expected, route in cases:
            with self.subTest(text=text, route=route):
                got = self.run_chat(text, routing=routing, forward=True,
                                    route=route)
                self.assertEqual(got["events"].count("send"), 1, got["events"])
                self.assertEqual(got["send_texts"], [expected])

    def test_local_commands_never_cross_the_send_boundary(self):
        back_fields = {self.BACK.DEATH_REALM_LEN: struct.pack("<Q", 0),
                       self.BACK.REALM_TAG: struct.pack("<Q", 0xFFFFFFFFFFFFFFFF),
                       self.BACK.DEATH_POS: struct.pack("<fff", 10.0, 20.0, 30.0)}
        kill_fields = {self.BACK.DEAD: b"\x00",
                       self.BACK.FLY_CAPABILITY: b"\x01",
                       self.BACK.FLY_TOGGLE: b"\x01",
                       self.BACK.HURT_COOLDOWN: struct.pack("<i", 5),
                       self.BACK.HEALTH: struct.pack("<i", 10)}
        cases = ((b".godmode", {}), (b".heal", {}),
                 (b".back", {"fields": back_fields}),
                 (b".kill", {"fields": kill_fields}),
                 (b".speed 3", {}), (b".tp 1 2 3", {}),
                 (b".hub", {"realm": 1, "flag": 1}))
        for text, options in cases:
            with self.subTest(text=text):
                got = self.run_chat(text, forward=True, **options)
                self.assertNotIn("send", got["events"], got["events"])

    def test_decline_forwarding_is_position_independent(self):
        # Same forwarding decision with the image mapped at 0x7FF700000000:
        # the stubs use rip-relative data and rel32 jumps only.
        base = 0x7FF700000000
        got = self.run_chat(b".where", forward=True, image_base=base)
        self.assertEqual(got["events"].count("send"), 1, got["events"])
        self.assertEqual(got["send_texts"], [b".where"])
        got = self.run_chat(b".godmode", forward=True, image_base=base)
        self.assertNotIn("send", got["events"], got["events"])
        self.assertEqual(got["god_flag"], 1)

    def run_dispatch(self, text, image_base=None):
        """Run the dispatcher entry hook alone: return (events, rax, pushes)."""
        chain = _Chain("server", image_base=image_base)
        uc, A = chain.uc, chain.at
        uc.mem_write(TEXT, text + b"\0" * 4)
        uc.mem_write(STACK, struct.pack("<Q", 0x50003000))
        events = []
        terminals = {0x50003000: "returned", A(self.slash.DISPATCH_REPLAY): "body"}

        def on_code(uc, address, size, userdata):
            if address in terminals:
                events.append(terminals[address])
                uc.emu_stop()

        uc.hook_add(UC_HOOK_CODE, on_code)
        uc.reg_write(UC_X86_REG_RCX, CLIENT)
        uc.reg_write(UC_X86_REG_RDX, TEXT)
        uc.reg_write(UC_X86_REG_R8, len(text))
        uc.reg_write(UC_X86_REG_RSP, STACK)
        uc.reg_write(UC_X86_REG_R13, 0x13)
        uc.reg_write(UC_X86_REG_R14, 0x14)
        uc.reg_write(UC_X86_REG_R15, 0x15)
        uc.emu_start(A(self.slash.DISPATCH_HOOK), 0, count=100)
        rsp = uc.reg_read(UC_X86_REG_RSP)
        pushed = [struct.unpack("<Q", bytes(uc.mem_read(rsp + i, 8)))[0]
                  for i in (0, 8, 0x10)]
        return events, uc.reg_read(UC_X86_REG_RAX), pushed

    def test_dispatcher_declines_dot_lines(self):
        # The stock dispatcher returns 1 for dot text without doing anything;
        # the hook returns 0 so the chain continues to the chat send.
        for text in (b".zzz", b".hub", b".where", b".pos1", b".tp Nobody"):
            with self.subTest(text=text):
                events, rax, _pushed = self.run_dispatch(text)
                self.assertEqual(events, ["returned"])
                self.assertEqual(rax, 0)

    def test_dispatcher_keeps_slash_lines(self):
        for text in (b"/help", b"/day", b"/tp 1 2 3"):
            with self.subTest(text=text):
                events, _rax, pushed = self.run_dispatch(text)
                self.assertEqual(events, ["body"])
                self.assertEqual(pushed, [0x13, 0x14, 0x15])

    def test_dispatcher_decline_is_position_independent(self):
        events, rax, _pushed = self.run_dispatch(b".zzz", image_base=0x7FF700000000)
        self.assertEqual(events, ["returned"])
        self.assertEqual(rax, 0)

@unittest.skipUnless(HAVE, "2001 executable or znw_pb-server mods not available")
class StatChain2001Tests(unittest.TestCase):
    """hub-speed stat + night vision + the /hub tick snap, one tick together."""

    SPEED, NV, TICK, RESUME = 0x14033B86D, 0x14033B876, 0x14033B87F, 0x14033B886
    APPLY_EFFECT = 0x1401FD5C0

    @classmethod
    def setUpClass(cls):
        from mods.clientside.src import slash_prefix_1207 as slash
        _Chain.plan("server")          # loads the extra mods into sys.modules
        hub_speed_1602 = sys.modules["hub_speed_1602"]
        hub_night_vision_1602 = sys.modules["hub_night_vision_1602"]
        cls.slash = slash
        cls.H = slash._H2001
        cls.DATA = slash._H2001_DATA
        if _Chain.source is None:
            _Chain.source = Path(EXE).read_bytes()
        cls.HS = hub_speed_1602._table(_Chain.source)[1]
        cls.NV = hub_night_vision_1602._table(_Chain.source)[1]

    def run_tick(self, factor=None, realm=1, pending=5):
        chain = _Chain("server")
        uc, H, DATA = chain.uc, self.H, self.DATA
        helper = H["HELPER_ADDRESS"]
        if factor is not None:
            uc.mem_write(self.HS.STUB_ADDRESS + 0xF0, struct.pack("<f", factor))
            uc.mem_write(self.HS.STUB_ADDRESS + 0xF4, struct.pack("<i", realm))
        uc.mem_write(CLIENT + H["REALM"], struct.pack("<i", realm))
        uc.mem_write(CLIENT + H["POSITION"], struct.pack("<fff", 1.0, 2.0, 3.0))
        uc.mem_write(CLIENT + H["PREVIOUS"], struct.pack("<fff", 4.0, 5.0, 6.0))
        uc.mem_write(CLIENT + H["VELOCITY"], struct.pack("<fff", 7.0, 8.0, 9.0))
        uc.mem_write(CLIENT + H["YAW"], struct.pack("<f", 0.25))
        uc.mem_write(CLIENT + H["PITCH"], struct.pack("<f", 0.5))
        uc.mem_write(CLIENT + 0xD6E0, struct.pack("<Q", 0x1234))
        uc.mem_write(helper + DATA["pending"], struct.pack("<H", pending))
        uc.mem_write(helper + DATA["hub_flag"], b"\0")
        uc.mem_write(self.NV.STATE_ADDRESS, struct.pack("<H", 400))
        ends, effects = [], []

        def on_code(uc, address, size, userdata):
            if address == self.APPLY_EFFECT:
                effects.append(address)
                chain.fake_ret()
            elif address == self.RESUME:
                ends.append(address)
                uc.emu_stop()

        uc.hook_add(UC_HOOK_CODE, on_code)
        uc.reg_write(UC_X86_REG_R15, CLIENT)
        uc.reg_write(UC_X86_REG_RSP, STACK)
        uc.reg_write(UC_X86_REG_XMM0,
                     struct.unpack("<Q", struct.pack("<f", 10.0) + bytes(4))[0])
        uc.reg_write(UC_X86_REG_XMM1,
                     struct.unpack("<Q", struct.pack("<f", 5.0) + bytes(4))[0])
        uc.emu_start(self.SPEED, 0, count=3000)
        return dict(ends=ends, effects=effects,
                    speed=struct.unpack("<f", bytes(uc.mem_read(CLIENT + 0x19E38, 4)))[0],
                    companion=struct.unpack("<f", bytes(uc.mem_read(CLIENT + 0x19E3C, 4)))[0],
                    position=struct.unpack("<fff", bytes(uc.mem_read(
                        CLIENT + H["POSITION"], 12))),
                    yaw=struct.unpack("<f", bytes(uc.mem_read(CLIENT + H["YAW"], 4)))[0],
                    pending=struct.unpack("<H", bytes(uc.mem_read(
                        helper + DATA["pending"], 2)))[0])

    def test_one_hall_tick_halves_speed_and_snaps_once(self):
        got = self.run_tick()
        self.assertEqual(got["ends"], [self.RESUME])
        self.assertAlmostEqual(got["speed"], 20.0, places=4)   # 10 * 2 in the Hall
        self.assertAlmostEqual(got["companion"], 5.0, places=4)  # untouched by NV
        for a, b in zip(got["position"], self.slash.DEFAULT_HALL_SPAWN):
            self.assertAlmostEqual(a, b, places=3)
        self.assertAlmostEqual(got["yaw"], self.slash.HALL_SPAWN_YAW, places=6)
        self.assertEqual(got["pending"], 0)

    def test_manual_factor_wins(self):
        got = self.run_tick(factor=3.0)
        self.assertAlmostEqual(got["speed"], 30.0, places=4)

    def test_leaving_the_hall_restores_1x(self):
        got = self.run_tick(realm=0, pending=0)
        self.assertAlmostEqual(got["speed"], 10.0, places=4)
        self.assertEqual(got["position"], (1.0, 2.0, 3.0))


if __name__ == "__main__":
    unittest.main()
