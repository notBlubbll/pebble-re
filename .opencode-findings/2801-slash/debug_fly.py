"""Debug the 2801 /fly emulation: print the unmapped fetch address."""
import struct
import sys
sys.path.insert(0, r'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble')
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UcError
from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                                UC_X86_REG_R8, UC_X86_REG_RBX, UC_X86_REG_RSP,
                                UC_X86_REG_RIP)
from mods.clientside.src import slash_prefix_1207 as bridge

H = bridge._H2801
CLIENT, TEXT, STACK = 0x30000000, 0x50000000, 0x40001000
machine = Uc(UC_ARCH_X86, UC_MODE_64)
pages = set()
addresses = [H["STUB_ADDRESS"], H["SHARED_ROUTER_ADDRESS"], H["ROUTE_STUB_ADDRESS"],
             H["CLEAR_STUB_ADDRESS"], H["REPLACE_STUB_ADDRESS"], H["TRAMPOLINE_ADDRESS"],
             H["DECLINE_MARK_STUB_ADDRESS"], H["DECLINE_CALL_STUB_ADDRESS"],
             H["DECLINE_CLIENT_ADDRESS"], H["DECLINE_FLAG_ADDRESS"], H["DECLINE_LEN_ADDRESS"],
             H["SPAWN_STUB_ADDRESS"], H["WE_STUB_ADDRESS"], H["LOCAL_SCAN_ADDRESS"],
             H["MISS_ROUTER_ADDRESS"], H["LOCAL_TABLE_ADDRESS"], H["HELPER_DATA_ADDRESS"],
             H["SLOT_CLIENT"], H["SLOT_SITE"], H["SLOT_CONT"], H["DISPATCH_STUB_ADDRESS"],
             H["CLEARCHAT_STR"]] + [a for a, _d in bridge._HELPER_2801_PIECES]
for address in addresses:
    pages.add(address & ~0xFFF)
for address in (H["TRIM"], H["PRINTER"], H["MODE_APPLY"], H["DISPATCHER"], H["RESUME"],
                 H["EPILOGUE"], H["TICK_RESUME"], H["ROUTE_CHAT"], H["ROUTE_COMMAND"],
                 H["DECLINE_CLEANUP"]):
    pages.add(address & ~0xFFF)
for page in sorted(pages):
    machine.mem_map(page, 0x1000)
machine.mem_map(CLIENT, 0x20000)
machine.mem_map(TEXT, 0x4000)
machine.mem_map(0x40000000, 0x4000)
for index, (address, blob) in enumerate(bridge._HELPER_2801_PIECES):
    machine.mem_write(address, blob)
machine.mem_write(H["HELPER_DATA_ADDRESS"], bytes(bridge._HELPER_2801_DATA_BLOCK))
machine.mem_write(H["STUB_ADDRESS"], bridge._make_main_stub_2801("local"))
machine.mem_write(H["LOCAL_SCAN_ADDRESS"], bridge._LOCAL_SCAN_2801)
machine.mem_write(H["MISS_ROUTER_ADDRESS"], bridge._MISS_ROUTER_2801)
machine.mem_write(H["SEND_REPLAY_ADDRESS"], bridge._SEND_REPLAY_2801)
machine.mem_write(H["SHARED_ROUTER_ADDRESS"], bridge._SHARED_ROUTER_2801)
machine.mem_write(H["SPAWN_STUB_ADDRESS"], bridge._make_spawn_stub_2801())
machine.mem_write(H["SPAWN_STUB_ADDRESS"] + len(bridge._make_spawn_stub_2801()),
                  bridge._make_gold_jump_2801())
machine.mem_write(H["WE_STUB_ADDRESS"], bridge._make_we_stub_2801())
machine.mem_write(H["CLEAR_STUB_ADDRESS"], bridge._make_clear_stub_2801())
machine.mem_write(H["REPLACE_STUB_ADDRESS"], bridge._make_router_2801("local"))
machine.mem_write(H["TRAMPOLINE_ADDRESS"], bridge._make_trampoline_2801())
machine.mem_write(H["CLEARCHAT_STR"], b"/clearchat\0")
text = b"/fly"
machine.mem_write(TEXT, text + b"\0" * 4)
client = CLIENT
machine.mem_write(client + H["SPAWN"], struct.pack("<fff", 12.5, 65.0, 34.5))
machine.mem_write(client + H["RESPAWN"], struct.pack("<fff", 12.5, 65.0, 34.5))
machine.mem_write(client + H["POSITION"], struct.pack("<fff", 1.0, 2.0, 3.0))
machine.mem_write(client + H["PREVIOUS"], struct.pack("<fff", 4.0, 5.0, 6.0))
machine.mem_write(client + H["VELOCITY"], struct.pack("<fff", 7.0, 8.0, 9.0))
machine.mem_write(client + H["YAW"], struct.pack("<f", 0.25))
machine.mem_write(client + H["PITCH"], struct.pack("<f", 0.5))
machine.mem_write(client + H["REALM"], struct.pack("<i", 0))
machine.mem_write(client + H["COINS"], struct.pack("<I", 7))
machine.mem_write(client + H["FLY_CAP"], bytes([1]))
machine.mem_write(client + H["FLY_TOGGLE"], b"\x00")
machine.mem_write(STACK + 0x70, struct.pack("<Q", client))

last = []
def on_instruction(uc, address, size, userdata):
    last.append(address)
    if len(last) > 30:
        last.pop(0)

def fake_ret(uc):
    rsp = uc.reg_read(UC_X86_REG_RSP)
    target = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
    uc.reg_write(UC_X86_REG_RSP, rsp + 8)
    uc.reg_write(UC_X86_REG_RIP, target)

def on_instruction2(uc, address, size, userdata):
    last.append(address)
    if len(last) > 30:
        last.pop(0)
    if 0x1403c5000 <= address < 0x1403c6000:
        print('in printer page at', hex(address))
    if address == H["PRINTER"]:
        fake_ret(uc)
    elif address == H["TRIM"]:
        uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RCX))
        fake_ret(uc)

machine.hook_add(UC_HOOK_CODE, on_instruction2)
machine.reg_write(UC_X86_REG_RCX, TEXT)
machine.reg_write(UC_X86_REG_RDX, len(text))
machine.reg_write(UC_X86_REG_RBX, client)
machine.reg_write(UC_X86_REG_RSP, STACK)
print("PRINTER page mapped:", (H["PRINTER"] & ~0xFFF) in pages, "count", len(pages))
print("bytes at call:", bytes(machine.mem_read(0x143d0c3cd, 8)).hex())
print("printer page read:", bytes(machine.mem_read(0x1403c5f60, 4)).hex())
import capstone as _cs
_md = _cs.Cs(_cs.CS_ARCH_X86, _cs.CS_MODE_64)
for _i in _md.disasm(bytes(machine.mem_read(0x143d0c3ca, 16)), 0x143d0c3ca):
    print(' ', hex(_i.address), _i.mnemonic, _i.op_str)
print([r for r in machine.mem_regions() if r[0] <= 0x1403c5f60 <= r[1]])
last.clear()
try:
    machine.emu_start(H["PRINTER"], 0, count=1)
    print("direct printer start ok, hook fired?", last)
except UcError as exc:
    print("direct error", exc, "rip", hex(machine.reg_read(UC_X86_REG_RIP)))
last.clear()
try:
    machine.emu_start(H["STUB_ADDRESS"], 0, count=20000)
except UcError as exc:
    print("error", exc, "rip", hex(machine.reg_read(UC_X86_REG_RIP)))
print("last", [hex(a) for a in last])
print("labels", {k: hex(v) for k, v in bridge._HELPER_2801_OFFSETS.items() if k in ('fly', 'fly_print', 'fly_nocap', 'resume', 'epilogue', 'tick')})
