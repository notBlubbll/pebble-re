"""Composed 2103 chat chain: the slash-prefix hooks together on build 2103.

The per-mod test (``test_slash_prefix_1207``) runs each stub in a synthetic
machine.  This one applies the real 2103 plan to the real image and executes it
from the T-chat routing block and from the command block, at the preferred base
and at a relocated base, with the client's own calls stubbed out.  It proves:

- the routing stub lets a '.' line enter the command chain;
- the main stub, local-command scan, helper and dispatcher run in order;
- a declined dot line crosses the send boundary exactly once, intact;
- a locally claimed row never reaches the send;
- '/' is rewritten to '.' and '//' to '/'.

Only the slash-prefix mod has a 2103 table so far, so this is the composed
slash-prefix chain, not the full roster chain of ``test_chat_chain_2001``.
Requires the 2103 executable; skipped otherwise.  Nothing launches the game.
"""
import struct
import unittest

try:
    import pefile
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RBX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_RDI, UC_X86_REG_RIP, UC_X86_REG_R8,
                                   UC_X86_REG_RSI, UC_X86_REG_RSP, UC_X86_REG_R14,
                                   UC_X86_REG_R15, UC_X86_REG_RAX)
except ImportError:                                        # pragma: no cover
    Uc = None

from mods.clientside.src import builds, pbmod

CLIENT, TEXT, STACK = 0x30000000, 0x50000000, 0x40001000
RELOCATED_BASE = 0x7FF700000000
EXE = builds.by_id("2103").find_exe()
HAVE = Uc is not None and EXE is not None


class _Chain2103:
    """The composed 2103 slash-prefix plan in unicorn, calls stubbed."""

    source = None
    plans = {}

    @classmethod
    def plan(cls, routing):
        if routing not in cls.plans:
            from mods.clientside.src import build_pbmod
            if cls.source is None:
                cls.source = EXE.read_bytes()
            mods = build_pbmod.default_mods(
                cls.source, worldedit_routing=routing, build="2103",
                environ={"PEBBLE_EXTRA_MODS": ""})
            patched, _ = pbmod.apply_mods(cls.source, mods)
            cls.plans[routing] = (mods, patched)
        return cls.plans[routing]

    def __init__(self, routing="local", image_base=None):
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


@unittest.skipUnless(HAVE, "2103 executable not available")
class ChatChain2103Tests(unittest.TestCase):
    """One chat line through every 2103 slash-prefix hook, together."""

    @classmethod
    def setUpClass(cls):
        from mods.clientside.src import slash_prefix_1207 as slash
        cls.slash = slash
        cls.H = slash._H2103
        cls.DATA = slash._H2103_DATA

    def run_chat(self, text, routing="local", dispatcher_handles=False,
                 realm=0, flag=0, route=False, forward=False, image_base=None,
                 local_row=None):
        chain = _Chain2103(routing, image_base=image_base)
        uc, H, DATA = chain.uc, self.H, self.DATA
        A = chain.at
        events, dispatches, prints, send_texts = [], [], [], []
        uc.mem_write(TEXT, text + b"\0" * 4)
        uc.mem_write(CLIENT + H["REALM"], struct.pack("<i", realm))
        uc.mem_write(CLIENT + H["POSITION"], struct.pack("<fff", 1.0, 2.0, 3.0))
        uc.mem_write(CLIENT + H["PREVIOUS"], struct.pack("<fff", 4.0, 5.0, 6.0))
        uc.mem_write(CLIENT + H["VELOCITY"], struct.pack("<fff", 7.0, 8.0, 9.0))
        uc.mem_write(CLIENT + H["YAW"], struct.pack("<f", 0.25))
        uc.mem_write(CLIENT + H["PITCH"], struct.pack("<f", 0.5))
        uc.mem_write(CLIENT + H["COINS"], struct.pack("<I", 7))
        uc.mem_write(CLIENT + H["FLY_CAP"], b"\x01")
        uc.mem_write(CLIENT + H["FLY_TOGGLE"], b"\x00")
        uc.mem_write(CLIENT + H["SPAWN"], struct.pack("<fff", 12.5, 65.0, 34.5))
        uc.mem_write(CLIENT + H["RESPAWN"], struct.pack("<fff", 12.5, 65.0, 34.5))
        uc.mem_write(A(H["HELPER_DATA_ADDRESS"]), bytes(self.slash._HELPER_2103_DATA_BLOCK))
        uc.mem_write(A(H["HELPER_DATA_ADDRESS"]) + DATA["hub_flag"], bytes([flag]))
        if local_row is not None:
            index, prefix = local_row
            uc.mem_write(A(H["LOCAL_TABLE_ADDRESS"]) + index * H["LOCAL_ROW_SIZE"],
                         self.slash.make_local_row(
                             index, prefix, A(H["SHARED_ROUTER_ADDRESS"]),
                             H["LOCAL_TABLE_ADDRESS"]))
        uc.mem_write(STACK + 0x70, struct.pack("<Q", CLIENT))

        terminals = {A(H["EPILOGUE"]): "epilogue", A(H["CHAT_PATH"]): "chat"}
        if forward:
            terminals = {A(H["ROUTE_CHAT"]): "send", A(H["DECLINE_CLEANUP"]): "cleanup"}
        elif route:
            terminals[A(H["ROUTE_CHAT"])] = "plain_chat"

        def on_code(uc, address, size, userdata):
            if address in terminals:
                if address == A(H["ROUTE_CHAT"]):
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
            elif address == A(H["DISPATCHER"]):
                rdx, r8 = uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8)
                dispatches.append(bytes(uc.mem_read(rdx, r8)))
                events.append("dispatcher")
                uc.reg_write(UC_X86_REG_RAX, 1 if dispatcher_handles else 0)
                chain.fake_ret()
            elif address == A(0x140035560):      # stock slash parser in the chain
                events.append("slash_parser")
                uc.reg_write(UC_X86_REG_RAX, 0)
                chain.fake_ret()
            elif address == A(0x142622C60):      # message formatter on the display path
                events.append("format")
                chain.fake_ret()
            elif address == A(H["STUB_ADDRESS"]):
                events.append("slash_main_stub")
            elif address == A(H["LOCAL_SCAN_ADDRESS"]):
                events.append("local_scan")
            elif address == A(H["REPLACE_STUB_ADDRESS"]):
                events.append("we_replace_router")
            elif address == A(H["WE_STUB_ADDRESS"]):
                events.append("we_stub")
            elif address == A(H["TRAMPOLINE_ADDRESS"]):
                events.append("trampoline")
            elif address == A(H["DECLINE_MARK_STUB_ADDRESS"]):
                events.append("decline_mark")
            elif address == A(H["DECLINE_CALL_STUB_ADDRESS"]):
                events.append("decline_call")
            elif address == A(H["SHARED_ROUTER_ADDRESS"]):
                events.append("shared_router")

        uc.hook_add(UC_HOOK_CODE, on_code)
        uc.reg_write(UC_X86_REG_RDI, CLIENT)
        uc.reg_write(UC_X86_REG_R14, TEXT)
        uc.reg_write(UC_X86_REG_R15, len(text))
        uc.reg_write(UC_X86_REG_RSP, STACK)
        if route:
            start = A(H["ROUTE_HOOK"])
        else:
            start = A(H["ROUTE_COMMAND"])
        uc.emu_start(start, 0, count=300000)
        return dict(events=events, dispatches=dispatches, prints=prints,
                    send_texts=send_texts,
                    text=bytes(uc.mem_read(TEXT, len(text) + 4)),
                    pending=struct.unpack("<H", bytes(uc.mem_read(
                        A(H["HELPER_DATA_ADDRESS"]) + DATA["pending"], 2)))[0],
                    hub_flag=bytes(uc.mem_read(
                        A(H["HELPER_DATA_ADDRESS"]) + DATA["hub_flag"], 1))[0],
                    final_rip=uc.reg_read(UC_X86_REG_RIP))

    def test_dot_line_enters_the_chain_and_crosses_the_send_boundary_once(self):
        got = self.run_chat(b".where", route=True, forward=True)
        self.assertEqual(got["send_texts"], [b".where"])
        self.assertIn("decline_mark", got["events"])
        self.assertIn("decline_call", got["events"])

    def test_local_row_is_consumed_before_the_send(self):
        got = self.run_chat(b".godmode", route=True, forward=True, local_row=(0, b"godmode"))
        self.assertEqual(got["send_texts"], [])
        self.assertEqual(got["events"][-1], "cleanup")
        self.assertIn("local_scan", got["events"])

    def test_single_slash_is_rewritten_to_dot(self):
        got = self.run_chat(b"/foo", route=True)
        self.assertEqual(got["dispatches"], [b".foo"])
        self.assertEqual(got["events"][-1], "chat")

    def test_double_slash_is_shifted_to_one(self):
        got = self.run_chat(b"//foo", route=True)
        self.assertEqual(got["dispatches"], [b"/foo"])
        self.assertEqual(got["events"][-1], "epilogue")

    def test_hub_arms_the_snap_and_crosses_the_send_boundary(self):
        got = self.run_chat(b"/hub", route=True, forward=True)
        self.assertEqual(got["send_texts"], [b".hub"])
        self.assertEqual(got["pending"], self.slash._ARM_TICKS)

    def test_hub_inside_the_hub_crosses_the_send_boundary_without_arming(self):
        # /hub from /edit (or the read-only Hub) must reach the server so it
        # can reload the world; the client must not snap the player.
        for text in (b"/hub", b".hub"):
            with self.subTest(text=text):
                got = self.run_chat(text, route=True, forward=True, realm=1, flag=1)
                self.assertEqual(got["send_texts"], [b".hub"])
                self.assertEqual(got["pending"], 0)

    def test_edit_arms_the_snap_and_crosses_the_send_boundary(self):
        # .edit and /edit join the Hub DIMENSION; the arm is client-side, the
        # line itself still reaches the server (send boundary).
        for text in (b".edit", b"/edit"):
            with self.subTest(text=text):
                got = self.run_chat(text, route=True, forward=True)
                self.assertEqual(got["send_texts"], [b".edit"])
                self.assertEqual(got["pending"], self.slash._ARM_TICKS)
                # Inside the Hub the line is still sent, but no snap is armed.
                got = self.run_chat(text, route=True, forward=True, realm=1, flag=1)
                self.assertEqual(got["send_texts"], [b".edit"])
                self.assertEqual(got["pending"], 0)

    def test_local_row_exits_to_the_shared_router_not_the_we_router(self):
        # 0x143463D98 is slash-prefix's WE/T-chat replace stub on 2103, not the
        # handler return router.  A god-mode row consumed by the local scan must
        # print and then leave through the shared router (.xdata + 0x80) to the
        # chat epilogue; exiting at the replace stub re-enters the dispatcher
        # with the handler's register state and crashed the live client.
        got = self.run_chat(b".godmode", route=True)
        self.assertEqual(got["prints"], [b"\xc2\xa7aGod mode enabled."])
        after = got["events"][got["events"].index("printer") + 1:]
        self.assertIn("shared_router", after)
        self.assertNotIn("we_replace_router", after)
        self.assertIn("epilogue", got["events"])

    def test_relocated_image_base_keeps_the_chain(self):
        got = self.run_chat(b".where", route=True, forward=True,
                            image_base=RELOCATED_BASE)
        self.assertEqual(got["send_texts"], [b".where"])


if __name__ == "__main__":
    unittest.main()
