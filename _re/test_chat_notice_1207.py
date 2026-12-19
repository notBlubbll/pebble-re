"""Offline tests for the 1602 clientside colored chat-notice injection hook."""
import struct
import unittest

from mods.clientside.src import chat_notice_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_R8, UC_X86_REG_RSP, UC_X86_REG_RIP,
                                   UC_X86_REG_RSI, UC_X86_REG_RDI)
except ImportError:
    Uc = None


class ChatNoticeValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            bridge.patch_image(b"not a Pebble executable")

    def test_rightclick_nop_is_on_by_default(self):
        self.assertTrue(bridge.rightclick_enabled(environ={}))
        for value in ("0", "false", "NO", " off "):
            self.assertFalse(bridge.rightclick_enabled(environ={bridge.RIGHTCLICK_ENV: value}))
        for value in ("1", "true", "YES", " on "):
            self.assertTrue(bridge.rightclick_enabled(environ={bridge.RIGHTCLICK_ENV: value}))

    def test_stub_fits_reloc_padding_and_hook_jump_round_trips(self):
        stub = bridge.make_stub()
        self.assertLessEqual(len(stub), 0x6C)
        self.assertEqual(bridge.STUB_ADDRESS, 0x142B8E794)
        self.assertEqual(len(bridge.make_hook_jump()), len(bridge.ORIGINAL))
        self.assertEqual(bridge.HOOK + 5 + struct.unpack_from(
            "<i", bridge.make_hook_jump(), 1)[0], bridge.STUB_ADDRESS)

    def test_helper_and_snowman_fit_shared_rdata_cave(self):
        self.assertEqual(len(bridge.make_helper()), len(bridge.HELPER))
        self.assertLessEqual(bridge.HELPER_ADDRESS + len(bridge.make_helper()),
                             bridge.RIGHTCLICK_STUB_ADDRESS)
        self.assertLessEqual(bridge.RIGHTCLICK_STUB_ADDRESS + len(bridge.make_rightclick_stub()),
                             bridge.SNOWMAN_HANDLER)
        self.assertLessEqual(bridge.SNOWMAN_HANDLER + len(bridge.make_snowman()),
                             bridge.IMMUNE_STUB_ADDRESS)
        self.assertLessEqual(bridge.IMMUNE_STUB_ADDRESS + len(bridge.make_immune_stub()),
                             0x14262E5F3)
        jump = bridge.make_immune_jump()
        self.assertEqual(len(jump), len(bridge.IMMUNE_ORIGINAL))
        self.assertEqual(bridge.IMMUNE_HOOK + 5 + struct.unpack_from("<i", jump, 1)[0],
                         bridge.IMMUNE_STUB_ADDRESS)
        rc_jump = bridge.make_rightclick_jump()
        self.assertEqual(len(rc_jump), len(bridge.RIGHTCLICK_ORIGINAL))
        self.assertEqual(bridge.RIGHTCLICK_HOOK + 5 + struct.unpack_from("<i", rc_jump, 1)[0],
                         bridge.RIGHTCLICK_STUB_ADDRESS)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class ChatNoticeCodeTests(unittest.TestCase):
    def run_stub(self, message, cap=0x100, realm=1, mob_len=0):
        stub = bridge.STUB_ADDRESS
        client, stack = 0x30000000, 0x40001000
        msg = 0x50000000
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((stub & ~0xfff, 0x2000), (client, 0x10000),
                              (stack - 0x1000, 0x4000), (msg, 0x1000),
                              (bridge.PRINTER & ~0xfff, 0x2000),
                              (bridge.DEALLOC & ~0xfff, 0x2000),
                              (bridge.NEXT_MESSAGE & ~0xfff, 0x2000),
                              (bridge.RESUME & ~0xfff, 0x2000),
                              (bridge.HELPER_ADDRESS & ~0xfff, 0x2000),
                              (bridge.SNOWMAN_HANDLER & ~0xfff, 0x2000)):
            try:
                machine.mem_map(address, size)
            except Exception:
                pass
        machine.mem_write(stub, bridge.make_stub())
        machine.mem_write(bridge.HELPER_ADDRESS, bridge.make_helper())
        machine.mem_write(bridge.SNOWMAN_HANDLER, bridge.make_snowman())
        machine.mem_write(msg, message)
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        machine.mem_write(client + 0x8570, struct.pack("<I", realm))
        machine.mem_write(client + bridge.MOB_VEC_LEN_OFFSET, struct.pack("<I", mob_len))
        machine.mem_write(stack + 0x258, struct.pack("<Q", cap))  # cap
        machine.mem_write(stack + 0x260, struct.pack("<Q", msg))  # ptr
        machine.mem_write(stack + 0x268, struct.pack("<Q", len(message)))  # len
        machine.mem_write(stack + 0x1C0, struct.pack("<Q", 0x7777))
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.reg_write(UC_X86_REG_RSI, 0x1111111111111111)
        machine.reg_write(UC_X86_REG_RDI, 0x2222222222222222)
        observed = {"prints": [], "frees": [], "summons": []}

        def on_instruction(uc, address, size, userdata):
            if address == bridge.SNOWMAN_HANDLER:
                observed["summons"].append(uc.reg_read(UC_X86_REG_RCX))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == bridge.DEALLOC:
                observed["frees"].append((uc.reg_read(UC_X86_REG_RCX),
                                          uc.reg_read(UC_X86_REG_RDX),
                                          uc.reg_read(UC_X86_REG_R8)))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == bridge.PRINTER:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(
                    (uc.reg_read(UC_X86_REG_RCX),
                     bytes(uc.mem_read(rdx, r8))))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (bridge.NEXT_MESSAGE, bridge.RESUME):
                observed["end"] = address
                observed["rax"] = uc.reg_read(UC_X86_REG_RAX)
                observed["rsp"] = uc.reg_read(UC_X86_REG_RSP)
                observed["rsi"] = uc.reg_read(UC_X86_REG_RSI)
                observed["rdi"] = uc.reg_read(UC_X86_REG_RDI)
                observed["mob_len"] = struct.unpack(
                    "<I", uc.mem_read(client + bridge.MOB_VEC_LEN_OFFSET, 4))[0]
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=200)
        return observed

    def test_marked_message_prints_colored_local_chat_line(self):
        result = self.run_stub(b"\x01\x02" + b"7" + b"Alice joined the world")
        self.assertEqual(result["end"], bridge.NEXT_MESSAGE)
        self.assertEqual(result["prints"], [
            (0x30000000, b"\xc2\xa77Alice joined the world")])
        self.assertEqual(result["frees"], [(0x50000000, 0x100, 1)])
        self.assertEqual(result["rsp"], 0x40001000)
        self.assertEqual(result["rsi"], 0x1111111111111111)
        self.assertEqual(result["rdi"], 0x2222222222222222)

    def test_green_color_code_is_forwarded(self):
        result = self.run_stub(b"\x01\x02" + b"a" + b"Bob left the world")
        self.assertEqual(result["prints"], [
            (0x30000000, b"\xc2\xa7aBob left the world")])

    def test_unmarked_error_falls_back_to_original_handler(self):
        result = self.run_stub(b"plain error")
        self.assertEqual(result["end"], bridge.RESUME)
        self.assertEqual(result["prints"], [])
        self.assertEqual(result["rax"], 0x7777)
        self.assertEqual(result["rsp"], 0x40001000)

    def test_zero_capacity_string_is_not_freed(self):
        result = self.run_stub(b"\x01\x02" + b"7" + b"Notice", cap=0)
        self.assertEqual(result["end"], bridge.NEXT_MESSAGE)
        self.assertEqual(result["frees"], [])

    def test_snowman_marker_calls_local_snowman_handler_in_hall(self):
        result = self.run_stub(b"\x01\x03snowman")
        self.assertEqual(result["end"], bridge.NEXT_MESSAGE)
        self.assertEqual(result["prints"], [])
        self.assertEqual(result["summons"], [0x30000000])
        self.assertEqual(result["frees"], [(0x50000000, 0x100, 1)])
        self.assertEqual(result["rsp"], 0x40001000)
        self.assertEqual(result["rsi"], 0x1111111111111111)
        self.assertEqual(result["rdi"], 0x2222222222222222)

    def test_snowman_marker_skips_summon_outside_hall(self):
        result = self.run_stub(b"\x01\x03snowman", realm=0)
        self.assertEqual(result["end"], bridge.NEXT_MESSAGE)
        self.assertEqual(result["summons"], [])
        self.assertEqual(result["frees"], [(0x50000000, 0x100, 1)])

    def test_killall_marker_clears_mob_vec_length_in_any_realm(self):
        for realm in (1, 0):
            with self.subTest(realm=realm):
                result = self.run_stub(b"\x01\x04killall", realm=realm, mob_len=7)
                self.assertEqual(result["end"], bridge.NEXT_MESSAGE)
                self.assertEqual(result["prints"], [])
                self.assertEqual(result["summons"], [])
                self.assertEqual(result["mob_len"], 0)
                self.assertEqual(result["frees"], [(0x50000000, 0x100, 1)])

    def test_snowman_handler_spawns_walking_actor_without_shop_record(self):
        client, stack = 0x30000000, 0x40001000
        actor_base, sentinel = 0x31000000, 0x32000000
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((client, 0x20000), (stack - 0x1000, 0x4000),
                              (actor_base, 0x4000),
                              (bridge.SNOWMAN_HANDLER & ~0xfff, 0x2000),
                              (bridge.ACTOR_SPAWN & ~0xfff, 0x2000),
                              (sentinel & ~0xfff, 0x2000)):
            try:
                machine.mem_map(address, size)
            except Exception:
                pass
        machine.mem_write(bridge.SNOWMAN_HANDLER, bridge.make_snowman())
        machine.mem_write(bridge.ACTOR_SPAWN, b"\xc3")  # ret; hooked below
        machine.mem_write(client + 0x14550, struct.pack("<fff", 10.0, 65.0, 20.0))
        machine.mem_write(client + bridge.ACTOR_PTR, struct.pack("<Q", actor_base))
        machine.mem_write(stack, struct.pack("<Q", sentinel))
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.reg_write(UC_X86_REG_RCX, client)
        seen = {}

        def on_instruction(uc, address, size, userdata):
            if address == bridge.ACTOR_SPAWN:
                seen["rcx"] = uc.reg_read(UC_X86_REG_RCX)
                seen["rdx"] = uc.reg_read(UC_X86_REG_RDX)
                seen["r8"] = uc.reg_read(UC_X86_REG_R8)
                seen["pos"] = struct.unpack("<fff", uc.mem_read(seen["r8"], 12))
                uc.reg_write(UC_X86_REG_RAX, 2)
            elif address == sentinel:
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(bridge.SNOWMAN_HANDLER, 0, count=200)
        self.assertEqual(seen["rcx"], client + bridge.ACTOR_VECTOR)
        self.assertEqual(seen["rdx"], 2)  # randomised appearance path
        self.assertEqual(seen["pos"], (13.0, 65.0, 23.0))
        record = actor_base + 2 * bridge.ACTOR_STRIDE
        self.assertEqual(machine.mem_read(record + 0x2e2, 1)[0], 0)  # snowman
        self.assertEqual(machine.mem_read(record + 0x2dc, 1)[0], 1)  # walks
        self.assertEqual(struct.unpack("<I", machine.mem_read(record + 0x190, 4))[0], 1)
        self.assertEqual(struct.unpack("<fff", machine.mem_read(record + 0x194, 12)),
                         (13.0, 65.0, 23.0))
        self.assertEqual(struct.unpack("<f", machine.mem_read(record + 0x1a0, 4))[0], 0.0)
        self.assertEqual(struct.unpack("<fff", machine.mem_read(record + 0x218, 12)),
                         (13.0, 65.0, 23.0))
        # The 0x90-byte shopkeeper/snowfolk vector is untouched.
        self.assertEqual(bytes(machine.mem_read(client + 0x10A58, 0x18)), bytes(0x18))

    def test_snowman_immune_stub_skips_hall_snowman_hits_only(self):
        cases = [
            # realm, kind, expect hit function called, expected al
            (1, 0, False, 0),
            (1, 1, True, 0x5A),
            (0, 0, True, 0x5A),
        ]
        for realm, kind, called, expected_al in cases:
            machine = Uc(UC_ARCH_X86, UC_MODE_64)
            for address, size in ((0x30000000, 0x10000),
                                  (bridge.SNOWMAN_HANDLER & ~0xfff, 0x2000),
                                  (bridge.ACTOR_HIT & ~0xfff, 0x2000),
                                  (bridge.IMMUNE_RESUME & ~0xfff, 0x2000),
                                  (0x40000000, 0x2000)):
                try:
                    machine.mem_map(address, size)
                except Exception:
                    pass
            machine.mem_write(bridge.IMMUNE_STUB_ADDRESS, bridge.make_immune_stub())
            machine.mem_write(bridge.ACTOR_HIT, b"\xc3")
            machine.mem_write(0x30000000 + bridge.REALM_OFFSET, struct.pack("<I", realm))
            machine.mem_write(0x30000000 + 0x2e2, bytes([kind]))
            stack = 0x40001000
            machine.reg_write(UC_X86_REG_RSP, stack)
            machine.reg_write(UC_X86_REG_RSI, 0x30000000)
            machine.reg_write(UC_X86_REG_RCX, 0x30000000)
            seen = {"hits": 0, "resumed": False}

            def on_instruction(uc, address, size, userdata):
                if address == bridge.ACTOR_HIT:
                    seen["hits"] += 1
                    uc.reg_write(UC_X86_REG_RAX, 0x5A)
                elif address == bridge.IMMUNE_RESUME:
                    seen["resumed"] = True
                    uc.emu_stop()

            machine.hook_add(UC_HOOK_CODE, on_instruction)
            machine.emu_start(bridge.IMMUNE_STUB_ADDRESS, 0, count=50)
            self.assertTrue(seen["resumed"], (realm, kind))
            self.assertEqual(seen["hits"], 1 if called else 0,
                             (realm, kind))
            self.assertEqual(machine.reg_read(UC_X86_REG_RAX) & 0xFF, expected_al,
                             (realm, kind))
            self.assertEqual(machine.reg_read(UC_X86_REG_RSP), stack)

    def test_snowman_rightclick_stub_nops_speech_only_for_kind_zero(self):
        header, actor_base, events = 0x30000000, 0x31000000, 0x32000000
        cases = (
            # label, header, data pointer, length, index, kind, speech expected
            ("kind0", header, actor_base, 3, 2, 0, False),
            ("kind1", header, actor_base, 3, 2, 1, True),
            ("kind7", header, actor_base, 3, 2, 7, True),
            ("null-header", 0, actor_base, 3, 0, 1, False),
            ("null-data", header, 0, 3, 0, 1, False),
            ("index-oob", header, actor_base, 3, 5, 1, False),
        )
        for label, hdr, data, length, index, kind, called in cases:
            with self.subTest(label=label):
                machine = Uc(UC_ARCH_X86, UC_MODE_64)
                for address, size in ((header, 0x2000),
                                      (actor_base, 0x4000),
                                      (events, 0x2000),
                                      (bridge.RIGHTCLICK_STUB_ADDRESS & ~0xfff, 0x2000),
                                      (bridge.ACTOR_SPEECH & ~0xfff, 0x2000),
                                      (bridge.RIGHTCLICK_RESUME & ~0xfff, 0x2000),
                                      (0x40000000, 0x2000)):
                    try:
                        machine.mem_map(address, size)
                    except Exception:
                        pass
                machine.mem_write(bridge.RIGHTCLICK_STUB_ADDRESS,
                                  bridge.make_rightclick_stub())
                machine.mem_write(bridge.ACTOR_SPEECH, b"\xc3")
                if hdr:
                    machine.mem_write(hdr + 8, struct.pack("<Q", data))
                    machine.mem_write(hdr + 0x10, struct.pack("<Q", length))
                if data:
                    machine.mem_write(data + index * bridge.ACTOR_STRIDE + 0x2e2,
                                      bytes([kind]))
                stack = 0x40001000
                machine.reg_write(UC_X86_REG_RSP, stack)
                machine.reg_write(UC_X86_REG_RCX, hdr)
                machine.reg_write(UC_X86_REG_RDX, index)
                machine.reg_write(UC_X86_REG_R8, events)
                seen = {"speech": 0, "resumed": False}

                def on_instruction(uc, address, size, userdata):
                    if address == bridge.ACTOR_SPEECH:
                        seen["speech"] += 1
                        self.assertEqual(uc.reg_read(UC_X86_REG_RCX), hdr)
                        self.assertEqual(uc.reg_read(UC_X86_REG_RDX), index)
                        self.assertEqual(uc.reg_read(UC_X86_REG_R8), events)
                        uc.reg_write(UC_X86_REG_RAX, 0x5A)
                    elif address == bridge.RIGHTCLICK_RESUME:
                        seen["resumed"] = True
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, on_instruction)
                machine.emu_start(bridge.RIGHTCLICK_STUB_ADDRESS, 0, count=50)
                self.assertTrue(seen["resumed"], label)
                self.assertEqual(seen["speech"], 1 if called else 0, label)
                if not called:
                    self.assertEqual(machine.reg_read(UC_X86_REG_RAX), 0)
                    self.assertEqual(machine.mem_read(events, 8), bytes(8), label)
                else:
                    self.assertEqual(machine.reg_read(UC_X86_REG_RAX), 0x5A)
                self.assertEqual(machine.reg_read(UC_X86_REG_RCX), hdr, label)
                self.assertEqual(machine.reg_read(UC_X86_REG_RDX), index, label)
                self.assertEqual(machine.reg_read(UC_X86_REG_R8), events, label)
                self.assertEqual(machine.reg_read(UC_X86_REG_RSP), stack)


if __name__ == "__main__":
    unittest.main()
