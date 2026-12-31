"""Test the 1602 .tp command bridge machine code in isolation, never a running client."""
import struct
import unittest

from mods.clientside.src import tp_bridge_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_R8, UC_X86_REG_R15, UC_X86_REG_RDI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RBX)
except ImportError:
    Uc = None


class TpBridgeValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            bridge.patch_image(b"not a Pebble executable")

    def test_stub_fits_the_tail_budget_and_relative_jump_round_trips(self):
        target = bridge.STUB_ADDRESS
        code = bridge.relative(b"\xe9", bridge.HOOK, target)
        self.assertEqual(bridge.HOOK + len(code) + struct.unpack("<i", code[1:])[0], target)
        self.assertEqual(bridge.STUB_ADDRESS, 0x142B8E800)
        self.assertLessEqual(len(bridge.make_stub()), 0x110)
        self.assertEqual(bridge.make_stub(), bridge.STUB)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class TpBridgeCodeTests(unittest.TestCase):
    def run_stub(self, text, connected=True):
        stub = bridge.STUB_ADDRESS
        client, stack, input_ptr = 0x30000000, 0x40001000, 0x50000000
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((stub & ~0xfff, 0x2000), (client, 0x10000),
                              (stack - 0x1000, 0x4000), (input_ptr, 0x1000),
                              (bridge.CONNECTED & ~0xfff, 0x2000),
                              (bridge.OFFLINE & ~0xfff, 0x2000),
                              (bridge.TELEPORT & ~0xfff, 0x2000),
                              (bridge.DONE & ~0xfff, 0x2000)):
            machine.mem_map(address, size)
        machine.mem_write(stub, bridge.make_stub())
        machine.mem_write(input_ptr, text)
        machine.mem_write(client + 0x8328, struct.pack("<I", 1 if connected else 0xffffffff))
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        machine.reg_write(UC_X86_REG_RAX, client)
        machine.reg_write(UC_X86_REG_R15, input_ptr)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"calls": []}

        def on_instruction(uc, address, size, userdata):
            if address == bridge.TELEPORT:
                slices = uc.reg_read(UC_X86_REG_RDX)
                argc = uc.reg_read(UC_X86_REG_R8)
                tokens = []
                for index in range(argc):
                    ptr, length = struct.unpack("<QQ", bytes(uc.mem_read(slices + index * 16, 16)))
                    tokens.append(bytes(uc.mem_read(ptr, length)))
                observed["calls"].append((uc.reg_read(UC_X86_REG_RCX), argc, tokens))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (bridge.CONNECTED, bridge.OFFLINE, bridge.DONE):
                observed["end"] = address
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=400)
        self.assertEqual(machine.reg_read(UC_X86_REG_RSP), stack)
        return observed

    def test_dot_and_slash_tp_parse_three_arguments(self):
        cases = {
            b".tp 1 2 3": [b"1", b"2", b"3"],
            b"/tp 10.5 ~ ~-2": [b"10.5", b"~", b"~-2"],
            b".TP  1\t2  3": [b"1", b"2", b"3"],
            b".tp ~ ~1 ~": [b"~", b"~1", b"~"],
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], bridge.DONE)
                self.assertEqual(len(result["calls"]), 1)
                client, argc, tokens = result["calls"][0]
                self.assertEqual(client, 0x30000000)
                self.assertEqual(argc, 3)
                self.assertEqual(tokens, expected)

    def test_unrelated_text_follows_the_original_connected_branch(self):
        for text in (b"", b"hello", b".tpa 1 2 3", b".tp 1 2", b".tp 1 2 3 4",
                     b"/tp home", b"/v", b"/give 1"):
            with self.subTest(text=text):
                self.assertEqual(self.run_stub(text),
                                 {"calls": [], "end": bridge.CONNECTED})
        self.assertEqual(self.run_stub(b".tp 1 2 3", connected=False),
                         {"calls": [], "end": bridge.OFFLINE})


@unittest.skipIf(Uc is None, "unicorn package not installed")
class TpBridge2001Tests(unittest.TestCase):
    """Emulate the 2001 tp stub: rax = text, rdx = length, rbx = client."""

    T = bridge._TP2001
    STUB_BYTES = bridge._TP2001_STUB

    def run_stub(self, text):
        stub = self.T["STUB_ADDRESS"]
        client, stack, input_ptr = 0x30000000, 0x40001000, 0x50000000
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((stub & ~0xfff, 0x2000), (client, 0x10000),
                              (stack - 0x1000, 0x4000), (input_ptr, 0x1000),
                              (self.T["TELEPORT"] & ~0xfff, 0x2000),
                              (self.T["FALL"] & ~0xfff, 0x2000)):
            machine.mem_map(address, size)
        machine.mem_write(stub, self.STUB_BYTES)
        machine.mem_write(input_ptr, text)
        machine.reg_write(UC_X86_REG_RAX, input_ptr)
        machine.reg_write(UC_X86_REG_RDX, len(text))
        machine.reg_write(UC_X86_REG_RBX, client)
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"calls": []}

        def on_instruction(uc, address, size, userdata):
            if address == self.T["TELEPORT"]:
                slices = uc.reg_read(UC_X86_REG_RDX)
                argc = uc.reg_read(UC_X86_REG_R8)
                tokens = []
                for index in range(argc):
                    ptr, length = struct.unpack("<QQ", bytes(uc.mem_read(slices + index * 16, 16)))
                    tokens.append(bytes(uc.mem_read(ptr, length)))
                observed["calls"].append((uc.reg_read(UC_X86_REG_RCX), argc, tokens))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (self.T["FALL"], self.T["EPILOGUE"]):
                observed["end"] = address
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=400)
        self.assertEqual(machine.reg_read(UC_X86_REG_RSP), stack)
        self.assertEqual(machine.reg_read(UC_X86_REG_RAX), input_ptr)
        self.assertEqual(machine.reg_read(UC_X86_REG_RDX), len(text))
        return observed

    def test_2001_dot_and_slash_tp_parse_three_arguments(self):
        cases = {
            b".tp 1 2 3": [b"1", b"2", b"3"],
            b"/tp 10.5 ~ ~-2": [b"10.5", b"~", b"~-2"],
            b".TP  1\t2  3": [b"1", b"2", b"3"],
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], self.T["EPILOGUE"])
                self.assertEqual(result["calls"], [(0x30000000, 3, expected)])

    def test_2001_unrelated_text_falls_through(self):
        for text in (b"hello", b".tpa 1 2 3", b".tp 1 2", b"/tp home"):
            with self.subTest(text=text):
                self.assertEqual(self.run_stub(text),
                                 {"calls": [], "end": self.T["FALL"]})
        # empty text replays the displaced `je 0x140079808`
        self.assertEqual(self.run_stub(b""), {"calls": [], "end": self.T["EPILOGUE"]})


@unittest.skipIf(Uc is None, "unicorn package not installed")
class TpBridge2801Tests(TpBridge2001Tests):
    """The 2801 table: hook 0x14008A3A2, cave 0x143D3B800, teleport 0x14008D080."""

    T = bridge._TP2801
    STUB_BYTES = bridge._TP2801_STUB

    def test_2801_layout_and_stub(self):
        t = self.T
        self.assertEqual(t["HOOK"], 0x14008A3A2)
        self.assertEqual(t["ORIGINAL"], bytes.fromhex("4885d20f845d040000"))
        self.assertEqual(t["STUB_ADDRESS"], 0x143D3B800)
        self.assertEqual(t["TELEPORT"], 0x14008D080)
        self.assertEqual(t["EPILOGUE"], 0x14008A808)
        self.assertEqual(t["FALL"], 0x14008A3AB)
        table = bridge.BUILDS["2801"]
        self.assertEqual(table["HOOK"], t["HOOK"])
        self.assertEqual(table["ORIGINAL"], t["ORIGINAL"])
        self.assertEqual(table["STUB_ADDRESS"], t["STUB_ADDRESS"])
        self.assertEqual(table["STUB"], bridge._TP2801_STUB)
        self.assertEqual(bridge.make_stub(t["STUB_ADDRESS"]), bridge._TP2801_STUB)
        # The 0xEC-byte stub starts the reloc_tail cave; slash-prefix's helper
        # starts at +0xEC.
        self.assertEqual(len(bridge._TP2801_STUB), 0xEC)

    def test_2801_relocated_base(self):
        # Every target in the stub is rel32: the same bytes must work when the
        # whole image is mapped elsewhere.
        shift = 0x7FF700000000 - 0x140000000
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        pages = {}
        for address, size in ((self.T["STUB_ADDRESS"] + shift, 0x2000),
                              (self.T["TELEPORT"] + shift, 0x2000),
                              (self.T["FALL"] + shift, 0x2000),
                              (self.T["EPILOGUE"] + shift, 0x2000),
                              (0x30000000, 0x10000),
                              (0x40000000, 0x4000),
                              (0x50000000, 0x1000)):
            page = address & ~0xfff
            pages[page] = max(pages.get(page, 0), size)
        for page in sorted(pages):
            size = pages[page]
            higher = [p for p in pages if p > page]
            if higher:
                size = min(size, min(higher) - page)
            machine.mem_map(page, size)
        text = b".tp 1 2 3"
        machine.mem_write(self.T["STUB_ADDRESS"] + shift, self.STUB_BYTES)
        machine.mem_write(0x50000000, text)
        machine.reg_write(UC_X86_REG_RAX, 0x50000000)
        machine.reg_write(UC_X86_REG_RDX, len(text))
        machine.reg_write(UC_X86_REG_RBX, 0x30000000)
        machine.reg_write(UC_X86_REG_RSP, 0x40001000)
        observed = {"calls": [], "end": None}

        def on_instruction(uc, address, size, userdata):
            if address == self.T["TELEPORT"] + shift:
                slices = uc.reg_read(UC_X86_REG_RDX)
                argc = uc.reg_read(UC_X86_REG_R8)
                tokens = []
                for index in range(argc):
                    ptr, length = struct.unpack("<QQ", bytes(uc.mem_read(slices + index * 16, 16)))
                    tokens.append(bytes(uc.mem_read(ptr, length)))
                observed["calls"].append((uc.reg_read(UC_X86_REG_RCX), argc, tokens))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (self.T["FALL"] + shift, self.T["EPILOGUE"] + shift):
                observed["end"] = address - shift
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(self.T["STUB_ADDRESS"] + shift, 0, count=400)
        self.assertEqual(observed["end"], self.T["EPILOGUE"])
        self.assertEqual(observed["calls"],
                         [(0x30000000, 3, [b"1", b"2", b"3"])])


if __name__ == "__main__":
    unittest.main()
